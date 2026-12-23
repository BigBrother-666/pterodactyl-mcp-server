from typing import Annotated

from fastmcp import Context
from pydantic import Field

from ...api.client import backups
from ...core.decorators import require_confirmation, tool_policy
from ...models.common import BackupUUID, Identifier, Page
from ...services.backups import create_backup
from ...services.capabilities import precheck


def register(mcp):
    @mcp.tool()
    @tool_policy("client.backups", "read")
    async def client_list_backups(
        ctx: Context, server_identifier: Identifier, page: Page = 1, *, panel
    ) -> dict:
        """分页查询已有备份，即使新增配额为零也可查询。"""
        return await backups.list_backups(panel, server_identifier, page)

    @mcp.tool()
    @tool_policy("client.backups", "write", preflight=precheck("backup.create"))
    @require_confirmation(lambda p: f"为服务器 {p['server_identifier']} 创建备份")
    async def client_create_backup(
        ctx: Context, server_identifier: Identifier, *, panel
    ) -> dict:
        """提交创建备份任务，备份完成情况请查询备份列表。"""
        return await create_backup(panel, server_identifier)

    @mcp.tool()
    @tool_policy("client.backups", "read")
    async def client_get_backup(
        ctx: Context, server_identifier: Identifier, backup_uuid: BackupUUID, *, panel
    ) -> dict:
        """查询指定备份的完成时间、成功标志、大小和校验信息。"""
        return await backups.details(panel, server_identifier, backup_uuid)

    @mcp.tool()
    @tool_policy("client.backups", "write", preflight=precheck("backup.delete"))
    @require_confirmation(
        lambda p: (
            f"切换服务器 {p['server_identifier']} 备份 {p['backup_uuid']} 的锁定状态。解锁后可能被自动轮换删除。"
        )
    )
    async def client_toggle_backup_lock(
        ctx: Context, server_identifier: Identifier, backup_uuid: BackupUUID, *, panel
    ) -> dict:
        """切换备份锁定状态，重复调用会反向切换。"""
        return await backups.toggle_lock(panel, server_identifier, backup_uuid)

    @mcp.tool()
    @tool_policy("client.backups", "destructive", preflight=precheck("backup.restore"))
    @require_confirmation(
        lambda p: (
            f"恢复服务器 {p['server_identifier']} 的备份 {p['backup_uuid']}，覆盖同名文件。"
            + ("恢复前将清空全部现有文件！" if p["truncate"] else "保留其他文件。")
        ),
        target=lambda p: p["server_identifier"],
    )
    async def client_restore_backup(
        ctx: Context,
        server_identifier: Identifier,
        backup_uuid: BackupUUID,
        truncate: Annotated[
            bool, Field(description="恢复前是否清空服务器文件，默认保留未被覆盖的文件")
        ] = False,
        *,
        panel,
    ) -> dict:
        """提交备份恢复任务，可能覆盖或删除现有文件。返回提交状态。"""
        return await backups.restore(panel, server_identifier, backup_uuid, truncate)

    @mcp.tool()
    @tool_policy("client.backups", "destructive", preflight=precheck("backup.delete"))
    @require_confirmation(
        lambda p: (
            f"永久删除服务器 {p['server_identifier']} 的备份 {p['backup_uuid']}。"
        ),
        target=lambda p: p["server_identifier"],
    )
    async def client_delete_backup(
        ctx: Context, server_identifier: Identifier, backup_uuid: BackupUUID, *, panel
    ) -> dict:
        """永久删除指定备份，删除后无法从此备份恢复。"""
        return await backups.delete(panel, server_identifier, backup_uuid)

    @mcp.tool()
    @tool_policy("client.backups", "sensitive", preflight=precheck("backup.download"))
    @require_confirmation(
        lambda p: (
            f"向当前客户端返回服务器 {p['server_identifier']} 备份 {p['backup_uuid']} 的临时下载链接，持有链接即可下载。"
        )
    )
    async def client_download_backup(
        ctx: Context, server_identifier: Identifier, backup_uuid: BackupUUID, *, panel
    ) -> dict:
        """获取临时 HTTPS 下载链接，包含敏感签名，请勿转发。"""
        return await backups.download(panel, server_identifier, backup_uuid)
