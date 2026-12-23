from fastmcp import Context

from ...api.application import databases
from ...core.decorators import require_confirmation, tool_policy
from ...models.application import DatabaseId, DatabaseInput, ServerId
from ...models.common import Page


def register(mcp):

    @mcp.tool()
    @tool_policy("application.databases", "read", api="application")
    async def application_list_databases(
        ctx: Context, server_id: ServerId, page: Page = 1, *, panel
    ) -> dict:
        """列出服务器数据库的数字 ID、主机 ID 及来源限制，排除密码。"""
        return await databases.listing(panel, server_id, page)

    @mcp.tool()
    @tool_policy("application.databases", "read", api="application")
    async def application_get_database(
        ctx: Context, server_id: ServerId, database_id: DatabaseId, *, panel
    ) -> dict:
        """按数字 ID 查询服务器数据库信息，排除密码。"""
        return await databases.details(panel, server_id, database_id)

    @mcp.tool()
    @tool_policy("application.databases", "write", api="application")
    @require_confirmation(
        lambda p: (
            f"为服务器 {p['server_id']} 创建数据库 {p['config']!r}，% 允许任意来源。"
        )
    )
    async def application_create_database(
        ctx: Context, server_id: ServerId, config: DatabaseInput, *, panel
    ) -> dict:
        """在指定主机创建服务器数据库，返回数据库资料，排除密码。"""
        return await databases.create(panel, server_id, config)

    @mcp.tool()
    @tool_policy("application.databases", "disruptive", api="application")
    @require_confirmation(
        lambda p: (
            f"轮换服务器 {p['server_id']} 的数据库 {p['database_id']} 密码，现有应用可能断连。"
        )
    )
    async def application_reset_database_password(
        ctx: Context, server_id: ServerId, database_id: DatabaseId, *, panel
    ) -> dict:
        """轮换数据库密码，现有连接配置需更新，新密码请在面板查看。"""
        return await databases.reset_password(panel, server_id, database_id)

    @mcp.tool()
    @tool_policy("application.databases", "destructive", api="application")
    @require_confirmation(
        lambda p: (
            f"永久删除服务器 {p['server_id']} 的数据库 {p['database_id']} 及全部内容。"
        ),
        target=lambda p: str(p["database_id"]),
    )
    async def application_delete_database(
        ctx: Context, server_id: ServerId, database_id: DatabaseId, *, panel
    ) -> dict:
        """永久删除服务器数据库及全部内容。"""
        return await databases.delete(panel, server_id, database_id)
