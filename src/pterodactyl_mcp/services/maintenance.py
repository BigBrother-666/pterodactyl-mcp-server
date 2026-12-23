"""一次征询覆盖全部变更，执行时使用本次确认过的服务器身份。"""

import asyncio
from hashlib import sha256
from uuid import UUID

from ..api.base import Panel, PanelError
from ..api.client import files, servers
from ..models.composite import MaintenancePlan
from .capabilities import validate_permissions
from .files import MAX_BYTES, write_preview
from .operations import TIMEOUT, bounded, failure, overall


def maintenance_plan(
    *permissions: str, check_permissions: bool, write_file: bool = False
):
    """不论是否启用可选权限预检，始终绑定所有目标 UUID 和文件版本。"""

    async def snapshot(panel: Panel, params: dict) -> MaintenancePlan:
        actions = params.get("actions")
        targets = (
            [(action.server_identifier, action.signal) for action in actions]
            if actions
            else [(params["server_identifier"], "restart")]
        )

        async def inspect_target(target):
            identifier, signal = target
            info = await servers.capabilities(panel, identifier)
            try:
                uuid = str(UUID(str(info["uuid"])))
            except ValueError:
                raise PanelError("无法核对目标服务器 UUID") from None
            if uuid[:8] != identifier.lower():
                raise PanelError("服务器短标识和 UUID 不匹配")
            if check_permissions:
                validate_permissions(info, permissions, {"signal": signal})
            return uuid, f"{identifier} {info['name']!r} ({uuid}) → {signal}"

        async with asyncio.timeout(TIMEOUT):
            rows = await bounded(targets, inspect_target)
            uuids = tuple(row[0] for row in rows)
            if len(uuids) != len(set(uuids)):
                raise PanelError("批量操作包含重复服务器")
            message = "目标及电源动作 " + "，".join(row[1] for row in rows) + "。"
            if write_file:
                message += await write_preview(panel, params)
            return MaintenancePlan(message, uuids)

    return snapshot


async def check_identity(panel: Panel, identifier: str, uuid: str) -> None:
    if (await servers.details(panel, identifier)).get("uuid") != uuid:
        raise PanelError("服务器身份发生变化，停止后续操作")


async def batch_power(panel: Panel, actions: list, plan: MaintenancePlan) -> dict:
    """单台失败不取消其他已确认目标。总截止时间包括排队与复核时间。"""
    deadline = asyncio.get_running_loop().time() + TIMEOUT

    async def submit(pair):
        action, uuid = pair
        identifier = action.server_identifier
        step = {"operation": action.signal, "server_identifier": identifier}
        sent = False
        try:
            async with asyncio.timeout_at(deadline):
                await check_identity(panel, identifier, uuid)
                if asyncio.get_running_loop().time() >= deadline:
                    raise TimeoutError
                sent = True
                step.update(await servers.power(panel, identifier, action.signal))
        except (PanelError, TimeoutError) as exc:
            step.update(failure(exc, write=sent))
        return step

    steps = await bounded(list(zip(actions, plan.uuids, strict=True)), submit)
    return {"status": overall(steps, "accepted"), "steps": steps}


async def update_and_restart(
    panel: Panel, identifier: str, path: str, content: str, uuid: str
) -> dict:
    """写入后核实文件摘要与目标身份，任何异常均禁止追加重启或回滚。"""
    steps = [{"operation": "write_file"}]
    try:
        async with asyncio.timeout(TIMEOUT):
            await files.write(panel, identifier, path, content)
            steps[0]["status"] = "accepted"
            steps.append({"operation": "verify_file"})
            await check_identity(panel, identifier, uuid)
            raw, cut = await files.contents(panel, identifier, path, MAX_BYTES)
            if cut or raw != content.encode():
                raise PanelError("写入后文件内容不符，未重启")
            steps[-1].update(status="completed", version=sha256(raw).hexdigest())
            steps.append({"operation": "restart"})
            await servers.power(panel, identifier, "restart")
            steps[-1]["status"] = "accepted"
        status = "accepted"
    except (PanelError, TimeoutError) as exc:
        steps[-1].update(failure(exc, write=steps[-1]["operation"] != "verify_file"))
        status = "partial_success" if len(steps) > 1 else steps[-1]["status"]
    return {"status": status, "steps": steps}


async def restart_and_wait(
    panel: Panel, identifier: str, timeout_seconds: int, uuid: str
) -> dict:
    """旧进程仍可能上报 running，需看到状态迁移或 uptime 回退。"""
    steps = [{"operation": "baseline"}]
    try:
        async with asyncio.timeout(TIMEOUT):
            before = await servers.resources(panel, identifier)
            await check_identity(panel, identifier, uuid)
            steps[0].update(status="completed", state=before["current_state"])
            steps.append({"operation": "restart"})
            await servers.power(panel, identifier, "restart")
            steps[-1]["status"] = "accepted"
        steps.append({"operation": "wait_running"})
        previous = before.get("resources", {}).get("uptime")
        transitioned = before["current_state"] == "offline"
        async with asyncio.timeout(timeout_seconds):
            while True:
                data = await servers.resources(panel, identifier)
                state = data["current_state"]
                steps[-1]["state"] = state
                uptime = data.get("resources", {}).get("uptime")
                if state in {"starting", "stopping", "offline"}:
                    transitioned = True
                if (
                    uptime is not None
                    and previous is not None
                    and 0 <= uptime < previous
                ):
                    transitioned = True
                if state == "running" and transitioned:
                    await check_identity(panel, identifier, uuid)
                    steps[-1]["status"] = "completed"
                    return {"status": "completed", "steps": steps}
                await asyncio.sleep(1)
    except (PanelError, TimeoutError) as exc:
        steps[-1].update(failure(exc, write=steps[-1]["operation"] == "restart"))
        # 不能因轮询失败重放整个变更工具。
        steps[-1]["error"]["retryable"] = False
        if steps[-1]["operation"] == "wait_running":
            steps[-1]["status"] = "unknown"
        return {"status": steps[-1]["status"], "steps": steps}
