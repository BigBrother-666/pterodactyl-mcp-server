"""管理端征询摘要与跨 API 身份核对。"""

import re
from uuid import UUID

from ..api.application import servers
from ..api.base import Panel, PanelError
from ..api.client import servers as client_servers

# 拒绝常见凭据参数和面板令牌，避免将它们放入征询消息。无法识别任意自定义秘密。
_SECRET = re.compile(
    r"ptl[ac]_|\bbearer\s+|(?:password|passwd|secret|token|api[_-]?key|private[_-]?key)(?:\s|[:=]|$)|://[^/\s]+@",
    re.IGNORECASE,
)


async def startup_snapshot(panel: Panel, params: dict) -> str:
    config = params["config"]
    if any(
        _SECRET.search(text)
        for text in (
            config.startup,
            *config.environment,
            *config.environment.values(),
            config.docker_image if hasattr(config, "docker_image") else config.image,
        )
    ):
        raise PanelError("启动配置可能包含凭据，请在面板中操作")
    # 绑定所有输入，但不在消息中展示变量值。
    return (
        f"配置 {config.model_dump(exclude={'environment'})!r}，"
        f"环境变量名 {sorted(config.environment)!r}（值已隐藏）。"
    )


async def build_snapshot(panel: Panel, params: dict) -> str:
    current = await servers.details(panel, params["server_id"])
    if (
        current.get("id") != params["server_id"]
        or not current.get("uuid")
        or not all(
            current.get(key) for key in ("allocation", "limits", "feature_limits")
        )
    ):
        raise PanelError("无法核实当前服务器身份和资源配额")
    return (
        f"服务器 UUID {current['uuid']}，当前主分配 {current['allocation']}，"
        f"当前资源 {current['limits']!r}，功能配额 {current['feature_limits']!r}。"
    )


async def map_server(client: Panel, application: Panel, server_id: int) -> dict:
    """只使用经完整 UUID 核实的短标识，避免同名或短前缀冲突。"""
    admin = await servers.details(application, server_id)
    try:
        uuid = UUID(str(admin.get("uuid")))
    except ValueError:
        raise PanelError("管理端缺少有效服务器 UUID") from None
    identifier = admin.get("identifier")
    if admin.get("id") != server_id or identifier != uuid.hex[:8]:
        raise PanelError("管理端服务器标识不一致")
    detail = await client_servers.details(client, identifier)
    if detail.get("identifier") != identifier or detail.get("uuid") != str(uuid):
        raise PanelError("两侧服务器身份不一致，无法映射")
    return {"server_id": server_id, "server_identifier": identifier, "uuid": str(uuid)}
