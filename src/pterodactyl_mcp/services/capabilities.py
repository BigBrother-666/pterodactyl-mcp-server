"""能力检查只依赖面板返回的信息，最终授权由面板执行。"""

from ..api.base import Panel, PanelError
from ..api.client import servers


def precheck(*permissions: str):
    async def check(panel: Panel, params: dict) -> str:
        info = await servers.capabilities(panel, params["server_identifier"])
        validate_permissions(info, permissions, params)
        if not info["uuid"]:
            raise PanelError("无法核对服务器 UUID")
        return f"目标 {info['name']!r} ({info['uuid']})。"

    return check


def validate_permissions(
    info: dict, permissions: tuple[str, ...], params: dict
) -> None:
    available = info["permissions"]
    for permission in permissions:
        if permission == "power":
            signal = params["signal"]
            permission = "control." + ("stop" if signal == "kill" else signal)
        if (
            isinstance(available, list)
            and "*" not in available
            and permission not in available
        ):
            raise PanelError(f"当前用户缺少权限 {permission}")
    if "backup.create" in permissions and info["feature_limits"].get("backups") == 0:
        raise PanelError("服务器备份配额为零")
    if ("backup.create" in permissions or "backup.restore" in permissions) and info[
        "installing"
    ]:
        raise PanelError("服务器正在安装，无法执行备份操作")
