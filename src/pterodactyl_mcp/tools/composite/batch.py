from fastmcp import Context

from ...core.decorators import require_confirmation, tool_policy
from ...models.composite import MaintenancePlan, power_actions
from ...services.maintenance import batch_power, maintenance_plan


def register(mcp):
    Actions = power_actions(
        mcp.settings.tools.options.client_server_power.allowed_signals
    )

    def target(params):
        if any(action.signal == "kill" for action in params["actions"]):
            return ",".join(action.server_identifier for action in params["actions"])
        return None

    def summary(params):
        text = "批量提交以上电源动作，可能导致停机和玩家断线。"
        if required := target(params):
            text += f"包含强制终止，可能丢失数据。请按顺序输入 {required}"
        return text

    @mcp.tool()
    @tool_policy(
        "composite.batch",
        "disruptive",
        requires=("client_get_server", "client_server_power"),
        snapshot=maintenance_plan(
            "power", check_permissions=mcp.settings.capabilities.enabled
        ),
    )
    @require_confirmation(summary, target=target)
    async def batch_server_power(
        ctx: Context, actions: Actions, *, panel, plan: MaintenancePlan
    ) -> dict:
        """一次确认后逐台提交电源动作，最多并发 4 台。含 kill 须核对整批标识。结果按输入顺序返回，accepted 表示已提交。"""
        return await batch_power(panel, actions, plan)
