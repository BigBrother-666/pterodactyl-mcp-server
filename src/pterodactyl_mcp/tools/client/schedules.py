from fastmcp import Context

from ...api.client import schedules
from ...core.decorators import require_confirmation, tool_policy
from ...models.common import Identifier
from ...models.schedules import ScheduleId, ScheduleInput, TaskId, TaskInput
from ...services.capabilities import precheck
from ...services.schedules import plan_preview


def register(mcp):
    preview = plan_preview(
        mcp.enabled, mcp.settings.tools.options.client_server_power.allowed_signals
    )

    def target(p):
        return p["server_identifier"]

    @mcp.tool()
    @tool_policy("client.schedules", "read")
    async def client_list_schedules(
        ctx: Context, server_identifier: Identifier, *, panel
    ) -> dict:
        """列出计划与下次执行时间，不返回任务载荷。"""
        return await schedules.listing(panel, server_identifier)

    @mcp.tool()
    @tool_policy("client.schedules", "sensitive")
    @require_confirmation(
        lambda p: f"读取 {target(p)} 计划 {p['schedule_id']} 的任务及命令内容。"
    )
    async def client_get_schedule(
        ctx: Context, server_identifier: Identifier, schedule_id: ScheduleId, *, panel
    ) -> dict:
        """查询完整计划及其任务载荷，可能包含敏感内容。"""
        return await schedules.details(panel, server_identifier, schedule_id)

    @mcp.tool()
    @tool_policy("client.schedules", "write", preflight=precheck("schedule.create"))
    @require_confirmation(lambda p: f"在 {target(p)} 创建计划 {p['config']!r}")
    async def client_create_schedule(
        ctx: Context, server_identifier: Identifier, config: ScheduleInput, *, panel
    ) -> dict:
        """创建 Cron 计划，默认暂停，任务另行添加。"""
        return await schedules.save(panel, server_identifier, config)

    @mcp.tool()
    @tool_policy(
        "client.schedules",
        "destructive",
        preflight=precheck("schedule.update"),
        snapshot=preview,
    )
    @require_confirmation(
        lambda p: (
            f"在 {target(p)} 替换计划 {p['schedule_id']} 的配置为 {p['config']!r}"
        ),
        target=target,
    )
    async def client_update_schedule(
        ctx: Context,
        server_identifier: Identifier,
        schedule_id: ScheduleId,
        config: ScheduleInput,
        *,
        panel,
    ) -> dict:
        """替换计划配置，启用后会按时运行计划内的任务。"""
        return await schedules.save(panel, server_identifier, config, schedule_id)

    @mcp.tool()
    @tool_policy(
        "client.schedules",
        "destructive",
        preflight=precheck("schedule.update"),
        snapshot=preview,
    )
    @require_confirmation(
        lambda p: f"在 {target(p)} 立即执行计划 {p['schedule_id']} 的全部任务。",
        target=target,
    )
    async def client_execute_schedule(
        ctx: Context, server_identifier: Identifier, schedule_id: ScheduleId, *, panel
    ) -> dict:
        """立即提交计划中的任务，可能造成停机。"""
        return await schedules.execute(panel, server_identifier, schedule_id)

    @mcp.tool()
    @tool_policy(
        "client.schedules", "destructive", preflight=precheck("schedule.delete")
    )
    @require_confirmation(
        lambda p: f"删除 {target(p)} 的计划 {p['schedule_id']} 及所有任务。",
        target=target,
    )
    async def client_delete_schedule(
        ctx: Context, server_identifier: Identifier, schedule_id: ScheduleId, *, panel
    ) -> dict:
        """永久删除计划及其任务。"""
        return await schedules.delete(panel, server_identifier, schedule_id)

    @mcp.tool()
    @tool_policy(
        "client.schedules",
        "destructive",
        preflight=precheck("schedule.update"),
        snapshot=preview,
    )
    @require_confirmation(
        lambda p: f"在 {target(p)} 的计划 {p['schedule_id']} 添加任务 {p['task']!r}",
        target=target,
    )
    async def client_create_task(
        ctx: Context,
        server_identifier: Identifier,
        schedule_id: ScheduleId,
        task: TaskInput,
        *,
        panel,
    ) -> dict:
        """在计划中新增一个任务，计划启用时会自动执行。"""
        return await schedules.save_task(panel, server_identifier, schedule_id, task)

    @mcp.tool()
    @tool_policy(
        "client.schedules",
        "destructive",
        preflight=precheck("schedule.update"),
        snapshot=preview,
    )
    @require_confirmation(
        lambda p: (
            f"将 {target(p)} 的计划 {p['schedule_id']} 任务 {p['task_id']} 改为 {p['task']!r}"
        ),
        target=target,
    )
    async def client_update_task(
        ctx: Context,
        server_identifier: Identifier,
        schedule_id: ScheduleId,
        task_id: TaskId,
        task: TaskInput,
        *,
        panel,
    ) -> dict:
        """替换指定任务的动作、载荷和执行延迟。"""
        return await schedules.save_task(
            panel, server_identifier, schedule_id, task, task_id
        )

    @mcp.tool()
    @tool_policy(
        "client.schedules", "destructive", preflight=precheck("schedule.update")
    )
    @require_confirmation(
        lambda p: f"从 {target(p)} 的计划 {p['schedule_id']} 删除任务 {p['task_id']}",
        target=target,
    )
    async def client_delete_task(
        ctx: Context,
        server_identifier: Identifier,
        schedule_id: ScheduleId,
        task_id: TaskId,
        *,
        panel,
    ) -> dict:
        """从计划中删除指定任务，后续执行顺序可能改变。"""
        return await schedules.delete_task(
            panel, server_identifier, schedule_id, task_id
        )
