import asyncio
import re

from ..api.base import Panel, PanelError
from ..api.client import backups, servers
from .operations import failure


async def _check_quota(panel: Panel, identifier: str) -> dict:
    server = await servers.details(panel, identifier)
    if (server.get("feature_limits") or {}).get("backups") == 0:
        raise PanelError("服务器备份配额为零")
    return server


async def create_backup(panel: Panel, identifier: str) -> dict:
    """零配额只限制创建，已有备份仍可查询。"""
    await _check_quota(panel, identifier)
    return await backups.create(panel, identifier)


async def backup_and_restart(
    panel: Panel,
    identifier: str,
    timeout_seconds: int,
    *,
    approved_uuid: str | None = None,
) -> dict:
    """只追踪刚创建的备份。等待超时或无法证明成功时禁止重启。"""
    # 等待可能持续数分钟，重启前再次核对完整 UUID，避免短标识被复用。
    server = await _check_quota(panel, identifier)
    expected = server.get("uuid")
    if not expected:
        raise PanelError("无法确认目标服务器 UUID")
    if approved_uuid is not None and expected != approved_uuid:
        raise PanelError("服务器身份发生变化，未创建备份")
    try:
        created = await backups.create(panel, identifier)
    except (PanelError, TimeoutError) as exc:
        step = {"operation": "create_backup", **failure(exc, write=True)}
        return {"status": step["status"], "steps": [step]}
    uuid = created.get("backup_uuid")
    steps = [{"operation": "create_backup", **created}]
    result = {"status": "partial_success", "steps": steps}
    try:
        if not uuid:
            raise PanelError("创建响应缺少备份 UUID，已停止")
        async with asyncio.timeout(timeout_seconds):
            while True:
                data = await backups.details(panel, identifier, uuid)
                if data.get("is_successful") is False and data.get("completed_at"):
                    steps[0]["status"] = "failed"
                    raise PanelError("备份失败，已停止")
                if data.get("completed_at"):
                    # 早期 v1 仅提供完成时间与 sha256_hash。
                    if data.get("is_successful") is True or (
                        "is_successful" not in data
                        and re.fullmatch(
                            r"[a-fA-F0-9]{64}", str(data.get("sha256_hash", ""))
                        )
                    ):
                        break
                    raise PanelError("无法确认备份成功，已停止")
                await asyncio.sleep(2)
        steps[0]["status"] = "completed"
        if (await servers.details(panel, identifier)).get("uuid") != expected:
            raise PanelError("服务器身份发生变化，未重启")
        steps.append({"operation": "restart", "status": "unknown"})
        steps[-1].update(await servers.power(panel, identifier, "restart"))
        result["status"] = "accepted"
    except TimeoutError:
        result["error"] = "等待备份超时，未重启。可按 UUID 查询进度"
    except PanelError as exc:
        if steps[-1]["operation"] == "restart":
            steps[-1].update(failure(exc, write=True))
        result["error"] = str(exc)
    except ValueError:
        result["error"] = "面板返回的 UUID 无效，未重启"
    return result
