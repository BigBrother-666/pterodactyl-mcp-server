from fastmcp import Context

from ...api.client import subusers
from ...core.decorators import require_confirmation, tool_policy
from ...models.common import Identifier
from ...models.resources import Email, Permissions, Subuser
from ...services.capabilities import precheck


def register(mcp):

    @mcp.tool()
    @tool_policy("client.subusers", "sensitive", preflight=precheck("user.read"))
    @require_confirmation(
        lambda p: (
            f"查询服务器子用户及其权限。 server_identifier={p['server_identifier']!r}"
        )
    )
    async def client_list_subusers(
        ctx: Context, server_identifier: Identifier, *, panel
    ) -> dict:
        """查询服务器子用户及其权限。"""
        return await subusers.list_subusers(panel, server_identifier)

    @mcp.tool()
    @tool_policy("client.subusers", "sensitive", preflight=precheck("user.read"))
    @require_confirmation(
        lambda p: (
            f"查询一个子用户的账户与授权信息。 server_identifier={p['server_identifier']!r} user_uuid={p['user_uuid']!r}"
        )
    )
    async def client_get_subuser(
        ctx: Context, server_identifier: Identifier, user_uuid: Subuser, *, panel
    ) -> dict:
        """查询一个子用户的账户与授权信息。"""
        return await subusers.get_subuser(panel, server_identifier, user_uuid)

    @mcp.tool()
    @tool_policy("client.subusers", "destructive", preflight=precheck("user.create"))
    @require_confirmation(
        lambda p: (
            f"邀请服务器子用户，并授予列出的权限。 server_identifier={p['server_identifier']!r} email={p['email']!r} permissions={p['permissions']!r}"
        ),
        target=lambda p: p["server_identifier"],
    )
    async def client_create_subuser(
        ctx: Context,
        server_identifier: Identifier,
        email: Email,
        permissions: Permissions,
        *,
        panel,
    ) -> dict:
        """邀请服务器子用户，并授予列出的权限。"""
        return await subusers.create_subuser(
            panel, server_identifier, email, permissions
        )

    @mcp.tool()
    @tool_policy("client.subusers", "destructive", preflight=precheck("user.update"))
    @require_confirmation(
        lambda p: (
            f"完整替换子用户权限。 server_identifier={p['server_identifier']!r} user_uuid={p['user_uuid']!r} permissions={p['permissions']!r}"
        ),
        target=lambda p: p["server_identifier"],
    )
    async def client_update_subuser(
        ctx: Context,
        server_identifier: Identifier,
        user_uuid: Subuser,
        permissions: Permissions,
        *,
        panel,
    ) -> dict:
        """完整替换子用户权限。"""
        return await subusers.update_subuser(
            panel, server_identifier, user_uuid, permissions
        )

    @mcp.tool()
    @tool_policy("client.subusers", "destructive", preflight=precheck("user.delete"))
    @require_confirmation(
        lambda p: (
            f"撤销子用户对服务器的全部访问权限。 server_identifier={p['server_identifier']!r} user_uuid={p['user_uuid']!r}"
        ),
        target=lambda p: p["server_identifier"],
    )
    async def client_delete_subuser(
        ctx: Context, server_identifier: Identifier, user_uuid: Subuser, *, panel
    ) -> dict:
        """撤销子用户对服务器的全部访问权限。"""
        return await subusers.delete_subuser(panel, server_identifier, user_uuid)
