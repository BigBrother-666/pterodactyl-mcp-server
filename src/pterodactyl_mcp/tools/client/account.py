from fastmcp import Context

from ...api.client import account
from ...core.decorators import tool_policy
from ...models.common import Page


def register(mcp):

    @mcp.tool()
    @tool_policy("client.account", "read")
    async def client_get_account(ctx: Context, *, panel) -> dict:
        """查询当前账户基本信息，隐藏邮箱和密钥。"""
        return await account.get_account(
            panel,
        )

    @mcp.tool()
    @tool_policy("client.account", "read")
    async def client_account_activity(ctx: Context, page: Page = 1, *, panel) -> dict:
        """分页查看账户活动类型和时间，排除 IP 和事件内容。"""
        return await account.account_activity(panel, page)

    @mcp.tool()
    @tool_policy("client.account", "read")
    async def client_show_permissions(ctx: Context, *, panel) -> dict:
        """查看面板定义的权限目录，不代表当前用户实际授权。"""
        return await account.show_permissions(
            panel,
        )
