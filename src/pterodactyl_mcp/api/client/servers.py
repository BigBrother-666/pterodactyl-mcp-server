from ...models.responses import project
from ...models.servers import public_server, server_page
from ..base import Panel, PanelError


async def list_servers(panel: Panel, page: int) -> dict:
    data = await panel.request("GET", params={"page": page})
    if not isinstance(data.get("data"), list):
        raise PanelError("面板未返回服务器清单")
    return server_page(data)


async def details(panel: Panel, identifier: str) -> dict:
    data = await panel.request("GET", f"/servers/{identifier}")
    if not isinstance(data.get("attributes"), dict):
        raise PanelError("面板未返回服务器详情")
    return public_server(data)


async def resources(panel: Panel, identifier: str) -> dict:
    data = await panel.request("GET", f"/servers/{identifier}/resources")
    attrs = data.get("attributes")
    if not isinstance(attrs, dict) or not isinstance(attrs.get("current_state"), str):
        raise PanelError("面板未返回有效运行状态")
    result = {k: attrs[k] for k in ("current_state", "is_suspended") if k in attrs}
    metrics = attrs.get("resources")
    if isinstance(metrics, dict):
        result["resources"] = {
            k: metrics[k]
            for k in (
                "cpu_absolute",
                "memory_bytes",
                "disk_bytes",
                "network_rx_bytes",
                "network_tx_bytes",
                "uptime",
            )
            if isinstance(metrics.get(k), (int, float))
        }
    return result


async def power(panel: Panel, identifier: str, signal: str) -> dict:
    return await panel.request(
        "POST", f"/servers/{identifier}/power", json={"signal": signal}
    )


async def command(panel: Panel, identifier: str, command: str) -> dict:
    return await panel.request(
        "POST", f"/servers/{identifier}/command", json={"command": command}
    )


async def capabilities(panel: Panel, identifier: str) -> dict:
    """仅保留预检所需字段，缺失的权限不可推断为已授权。"""
    data = await panel.request("GET", f"/servers/{identifier}")
    attrs = data.get("attributes", {})
    meta = data.get("meta", {})
    return {
        "uuid": attrs.get("uuid"),
        "name": attrs.get("name"),
        "feature_limits": attrs.get("feature_limits") or {},
        "permissions": meta.get("user_permissions"),
        "suspended": attrs.get("is_suspended", attrs.get("suspended")),
        "installing": attrs.get("is_installing"),
    }


async def server_activity(panel: Panel, server_identifier: str, page: int) -> dict:
    return project(
        await panel.request(
            "GET", f"/servers/{server_identifier}/activity", params={"page": page}
        ),
        ("id", "event", "timestamp", "is_api"),
    )
