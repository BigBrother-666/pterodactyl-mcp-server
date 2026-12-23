from ..api.base import PanelError
from ..api.client import schedules

OPERATIONS = {
    "power": "client_server_power",
    "command": "client_send_command",
    "backup": "client_create_backup",
}


def plan_preview(enabled, signals):
    """逐个检查已存在的任务，避免计划绕过底层动作限制。"""

    def validate(action, payload):
        if OPERATIONS.get(action) not in enabled:
            raise PanelError("该计划包含不可用的操作")
        if action == "power" and payload not in signals:
            raise PanelError("计划中的电源动作已被禁用")
        if action == "command" and (
            not payload or "\n" in payload or "\r" in payload or len(payload) > 512
        ):
            raise PanelError("计划命令须为单行且不超过 512 字符")

    async def snapshot(panel, params):
        task = params.get("task")
        if task:
            validate(task.action, task.payload)
        details = await schedules.details(
            panel, params["server_identifier"], params["schedule_id"]
        )
        items = details.get("relationships", {}).get("tasks", {}).get("data")
        if not isinstance(items, list):
            raise PanelError("无法核对计划内任务")
        actions = []
        for item in items:
            attrs = item["attributes"]
            action, payload = attrs["action"], attrs["payload"]
            validate(action, payload)
            actions.append((attrs["id"], action, payload, attrs.get("time_offset")))
        text = f"当前计划 {details['name']!r}，任务（ID、动作、载荷、延迟秒数）{actions!r}。"
        if len(text) > 4096:
            raise PanelError("计划过长，无法完整征询")
        return text

    return snapshot
