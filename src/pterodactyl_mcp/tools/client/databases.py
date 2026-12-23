from fastmcp import Context

from ...api.client import databases
from ...core.decorators import require_confirmation, tool_policy
from ...models.common import Identifier
from ...models.resources import DatabaseId, DatabaseName, Remote
from ...services.capabilities import precheck


def register(mcp):

    @mcp.tool()
    @tool_policy("client.databases", "read")
    async def client_list_databases(
        ctx: Context, server_identifier: Identifier, *, panel
    ) -> dict:
        """列出服务器数据库，排除密码和关联凭据。"""
        return await databases.list_databases(panel, server_identifier)

    @mcp.tool()
    @tool_policy("client.databases", "write", preflight=precheck("database.create"))
    @require_confirmation(
        lambda p: (
            f"创建数据库并设置允许访问的来源，不返回密码。 server_identifier={p['server_identifier']!r} database={p['database']!r} remote={p['remote']!r}"
        )
    )
    async def client_create_database(
        ctx: Context,
        server_identifier: Identifier,
        database: DatabaseName,
        remote: Remote,
        *,
        panel,
    ) -> dict:
        """创建数据库并设置允许访问的来源，不返回密码。"""
        return await databases.create_database(
            panel, server_identifier, database, remote
        )

    @mcp.tool()
    @tool_policy(
        "client.databases", "disruptive", preflight=precheck("database.update")
    )
    @require_confirmation(
        lambda p: (
            f"轮换数据库密码，现有应用需更新连接配置，新密码请在面板查看。 server_identifier={p['server_identifier']!r} database_id={p['database_id']!r}"
        )
    )
    async def client_rotate_database_password(
        ctx: Context, server_identifier: Identifier, database_id: DatabaseId, *, panel
    ) -> dict:
        """轮换数据库密码，现有应用需更新连接配置，新密码请在面板查看。"""
        return await databases.rotate_database_password(
            panel, server_identifier, database_id
        )

    @mcp.tool()
    @tool_policy(
        "client.databases", "destructive", preflight=precheck("database.delete")
    )
    @require_confirmation(
        lambda p: (
            f"永久删除数据库及其中全部数据。 server_identifier={p['server_identifier']!r} database_id={p['database_id']!r}"
        ),
        target=lambda p: p["server_identifier"],
    )
    async def client_delete_database(
        ctx: Context, server_identifier: Identifier, database_id: DatabaseId, *, panel
    ) -> dict:
        """永久删除数据库及其中全部数据。"""
        return await databases.delete_database(panel, server_identifier, database_id)
