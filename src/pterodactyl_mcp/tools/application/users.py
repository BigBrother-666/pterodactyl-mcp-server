from fastmcp import Context

from ...api.application import users
from ...core.decorators import require_confirmation, tool_policy
from ...models.application import ExternalId, UserId, UserInput
from ...models.common import Page


def register(mcp):

    @mcp.tool()
    @tool_policy("application.users", "sensitive", api="application")
    @require_confirmation(lambda p: f"读取第 {p['page']} 页用户资料，含邮箱。")
    async def application_list_users(ctx: Context, page: Page = 1, *, panel) -> dict:
        """分页查询用户资料，包含邮箱和管理员标志。"""
        return await users.listing(panel, page)

    @mcp.tool()
    @tool_policy("application.users", "sensitive", api="application")
    @require_confirmation(lambda p: f"读取用户 {p['user_id']} 的资料及邮箱。")
    async def application_get_user(ctx: Context, user_id: UserId, *, panel) -> dict:
        """按数字 ID 查询用户基本资料及邮箱。"""
        return await users.details(panel, user_id)

    @mcp.tool()
    @tool_policy("application.users", "sensitive", api="application")
    @require_confirmation(
        lambda p: f"读取外部 ID 为 {p['external_id']!r} 的用户资料及邮箱。"
    )
    async def application_get_user_by_external_id(
        ctx: Context, external_id: ExternalId, *, panel
    ) -> dict:
        """按外部 ID 查询用户基本资料及邮箱。"""
        return await users.external(panel, external_id)

    @mcp.tool()
    @tool_policy("application.users", "write", api="application")
    @require_confirmation(lambda p: f"创建普通用户 {p['config']!r}，面板可能发送邮件。")
    async def application_create_user(
        ctx: Context, config: UserInput, *, panel
    ) -> dict:
        """创建普通用户，面板可能发送设置密码邮件，返回用户标识。"""
        return await users.create(panel, config)

    @mcp.tool()
    @tool_policy("application.users", "destructive", api="application")
    @require_confirmation(
        lambda p: (
            f"替换用户 {p['user_id']} 的资料为 {p['config']!r}，修改邮箱会改变找回密码的收件人。"
        ),
        target=lambda p: str(p["user_id"]),
    )
    async def application_update_user(
        ctx: Context, user_id: UserId, config: UserInput, *, panel
    ) -> dict:
        """修改用户资料和登录邮箱，返回用户标识。无法设置密码和管理员权限。"""
        return await users.update(panel, user_id, config)

    @mcp.tool()
    @tool_policy("application.users", "destructive", api="application")
    @require_confirmation(
        lambda p: f"永久删除用户 {p['user_id']}。", target=lambda p: str(p["user_id"])
    )
    async def application_delete_user(ctx: Context, user_id: UserId, *, panel) -> dict:
        """永久删除用户，需先转移其服务器。"""
        return await users.delete(panel, user_id)
