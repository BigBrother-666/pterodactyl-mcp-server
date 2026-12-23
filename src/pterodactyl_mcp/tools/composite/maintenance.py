from typing import Annotated

from fastmcp import Context
from pydantic import Field

from ...core.decorators import require_confirmation, tool_policy
from ...models.common import Identifier
from ...models.composite import MaintenancePlan, WaitSeconds
from ...models.files import Path, Text, Version
from ...services import backups, maintenance


def register(mcp):
    @mcp.tool()
    @tool_policy(
        "composite.maintenance",
        "disruptive",
        requires=(
            "client_get_server",
            "client_create_backup",
            "client_get_backup",
            "client_server_power",
        ),
        required_signal="restart",
        snapshot=maintenance.maintenance_plan(
            "backup.create",
            "backup.read",
            "control.restart",
            check_permissions=mcp.settings.capabilities.enabled,
        ),
    )
    @require_confirmation(
        lambda p: (
            f"为服务器 {p['server_identifier']} 创建备份，最多等待 {p['timeout_seconds']} 秒，仅在备份成功后重启。重启将断开在线玩家。"
        )
    )
    async def backup_and_restart(
        ctx: Context,
        server_identifier: Identifier,
        timeout_seconds: Annotated[
            int, Field(ge=1, le=600, description="等待备份的最长秒数，超时后不重启")
        ] = 60,
        *,
        panel,
        plan: MaintenancePlan,
    ) -> dict:
        """确认一次后创建备份，校验成功后提交重启，逐步返回状态。"""
        return await backups.backup_and_restart(
            panel, server_identifier, timeout_seconds, approved_uuid=plan.uuids[0]
        )

    @mcp.tool()
    @tool_policy(
        "composite.maintenance",
        "disruptive",
        requires=("client_get_server", "client_get_resources", "client_server_power"),
        required_signal="restart",
        snapshot=maintenance.maintenance_plan(
            "control.restart", check_permissions=mcp.settings.capabilities.enabled
        ),
    )
    @require_confirmation(
        lambda p: (
            f"重启服务器 {p['server_identifier']} 将断开玩家，最多等待 {p['timeout_seconds']} 秒确认恢复运行。"
        )
    )
    async def restart_and_wait(
        ctx: Context,
        server_identifier: Identifier,
        timeout_seconds: WaitSeconds = 60,
        *,
        panel,
        plan: MaintenancePlan,
    ) -> dict:
        """提交一次重启并等待恢复运行，观察到状态迁移或运行时长重置后才确认完成，超时返回 unknown。"""
        return await maintenance.restart_and_wait(
            panel, server_identifier, timeout_seconds, plan.uuids[0]
        )

    @mcp.tool()
    @tool_policy(
        "composite.maintenance",
        "disruptive",
        requires=(
            "client_get_server",
            "client_list_files",
            "client_write_file",
            "client_server_power",
        ),
        required_signal="restart",
        snapshot=maintenance.maintenance_plan(
            "file.update",
            "control.restart",
            check_permissions=mcp.settings.capabilities.enabled,
            write_file=True,
        ),
    )
    @require_confirmation(
        lambda p: (
            f"先在服务器 {p['server_identifier']} 创建或完整覆盖 {p['path']!r}，原内容将丢失。"
            f"新内容（转义显示）{p['content']!r}。核对写入内容后重启，玩家将断线。失败不自动回滚。"
        )
    )
    async def update_config_and_restart(
        ctx: Context,
        server_identifier: Identifier,
        path: Path,
        content: Text,
        expected_version: Version = None,
        *,
        panel,
        plan: MaintenancePlan,
    ) -> dict:
        """按版本检查创建或覆盖小型文本配置，写后核对内容再提交重启，返回各步骤状态，不返回文件内容。"""
        return await maintenance.update_and_restart(
            panel, server_identifier, path, content, plan.uuids[0]
        )
