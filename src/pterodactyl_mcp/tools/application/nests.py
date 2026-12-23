from fastmcp import Context

from ...api.application import nests
from ...core.decorators import tool_policy
from ...models.application import EggId, NestId
from ...models.common import Page


def register(mcp):

    @mcp.tool()
    @tool_policy("application.nests", "read", api="application")
    async def application_list_nests(ctx: Context, page: Page = 1, *, panel) -> dict:
        """分页列出 Nest 分类和数字 ID。"""
        return await nests.listing(panel, page)

    @mcp.tool()
    @tool_policy("application.nests", "read", api="application")
    async def application_get_nest(ctx: Context, nest_id: NestId, *, panel) -> dict:
        """查询指定 Nest 的名称、UUID 和说明。"""
        return await nests.details(panel, nest_id)

    @mcp.tool()
    @tool_policy("application.nests", "read", api="application")
    async def application_list_eggs(
        ctx: Context, nest_id: NestId, page: Page = 1, *, panel
    ) -> dict:
        """列出指定 Nest 下的 Egg 和默认镜像，不返回脚本。"""
        return await nests.eggs(panel, nest_id, page)

    @mcp.tool()
    @tool_policy("application.nests", "read", api="application")
    async def application_get_egg(
        ctx: Context, nest_id: NestId, egg_id: EggId, *, panel
    ) -> dict:
        """查询指定 Egg 的模板摘要和默认镜像，不返回脚本或变量。"""
        return await nests.egg(panel, nest_id, egg_id)
