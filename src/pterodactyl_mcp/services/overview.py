import asyncio
import re

from ..api.base import Panel, PanelError
from ..api.client import servers
from .operations import TIMEOUT, bounded, collect, failure, overall


async def server_overview(panel: Panel, identifier: str) -> dict:
    """复用同一请求的面板客户端，合并配额和实时用量。"""
    result = await _overview_steps(panel, identifier)
    # 延续现有成功响应，失败时额外提供分步错误和已取得的数据。
    if result["status"] == "completed":
        return {"server": result["server"], "resources": result["resources"]}
    return result


async def _overview_steps(panel: Panel, identifier: str) -> dict:
    return await collect(
        {
            "server": lambda: servers.details(panel, identifier),
            "resources": lambda: servers.resources(panel, identifier),
        }
    )


async def search(panel: Panel, query: str, page: int, max_pages: int) -> dict:
    """按面板分页边界继续搜索，不根据名称自动选择目标。"""
    matches = []
    steps = []
    next_page = page
    deadline = asyncio.get_running_loop().time() + TIMEOUT
    for current in range(page, page + max_pages):
        step = {"operation": "list_servers", "page": current}
        steps.append(step)
        try:
            async with asyncio.timeout_at(deadline):
                result = await servers.list_servers(panel, current)
        except (PanelError, TimeoutError) as exc:
            step.update(failure(exc))
            break
        step["status"] = "completed"
        for row in result["servers"]:
            if any(
                query.casefold() in str(row.get(k, "")).casefold()
                for k in ("name", "identifier", "uuid")
            ):
                matches.append(row)
        total = result["pagination"].get("total_pages")
        if not isinstance(total, int) or current >= total:
            next_page = None
            break
        next_page = current + 1
    return {
        "status": overall(steps),
        "steps": steps,
        "servers": matches,
        "next_page": next_page,
    }


async def with_status(panel: Panel, page: int) -> dict:
    deadline = asyncio.get_running_loop().time() + TIMEOUT
    async with asyncio.timeout_at(deadline):
        result = await servers.list_servers(panel, page)

    async def status(server):
        identifier = server.get("identifier")
        step = {"operation": "get_resources", "server_identifier": identifier}
        try:
            # 即使短标识来自面板，也先检查路径段。
            if not isinstance(identifier, str) or not re.fullmatch(
                "[a-zA-Z0-9]{8}", identifier
            ):
                raise PanelError("无效的服务器短标识")
            async with asyncio.timeout_at(deadline):
                resources = await servers.resources(panel, identifier)
            step["status"] = "completed"
            server["resources"] = resources
        except (PanelError, TimeoutError) as exc:
            server["resources"] = None
            step.update(failure(exc))
        return step

    steps = await bounded(result["servers"], status)
    return {**result, "steps": steps, "status": overall(steps)}


async def diagnose(panel: Panel, identifier: str) -> dict:
    data = await _overview_steps(panel, identifier)
    server = data["server"] or {}
    resources = data["resources"] or {}
    state = resources.get("current_state")
    findings = []
    unknown = []
    if state is None:
        unknown.append("current_state")
    elif state != "running":
        findings.append(f"服务器当前状态为 {state}")
    if server.get("is_suspended", server.get("suspended")) or resources.get(
        "is_suspended"
    ):
        findings.append("服务器已暂停")
    if server.get("is_installing"):
        findings.append("服务器正在安装")
    usage = {}
    for key in ("memory", "disk"):
        limit = server.get("limits", {}).get(key)
        used = resources.get("resources", {}).get(key + "_bytes")
        if (
            not isinstance(limit, (float, int))
            or limit < 0
            or not isinstance(used, (float, int))
        ):
            unknown.append(key)
        elif limit > 0:
            percent = used * 100 / (limit * 1024**2)
            usage[key] = round(percent, 2)
            if percent >= 90:
                findings.append(
                    f"{'内存' if key == 'memory' else '磁盘'}用量达到配额的 {percent:.1f}%"
                )
    return {**data, "findings": findings, "unknown": unknown, "usage_percent": usage}
