from fastmcp import Context

from ...api.application import locations
from ...core.decorators import require_confirmation, tool_policy
from ...models.application import LocationId, LocationInput
from ...models.common import Page


def register(mcp):

    @mcp.tool()
    @tool_policy("application.locations", "read", api="application")
    async def application_list_locations(
        ctx: Context, page: Page = 1, *, panel
    ) -> dict:
        """分页列出地区名称和数字 ID。"""
        return await locations.listing(panel, page)

    @mcp.tool()
    @tool_policy("application.locations", "read", api="application")
    async def application_get_location(
        ctx: Context, location_id: LocationId, *, panel
    ) -> dict:
        """查询地区短名称和描述。"""
        return await locations.details(panel, location_id)

    @mcp.tool()
    @tool_policy("application.locations", "write", api="application")
    @require_confirmation(lambda p: f"创建地区 {p['config']!r}")
    async def application_create_location(
        ctx: Context, config: LocationInput, *, panel
    ) -> dict:
        """创建地区并返回地区资料。"""
        return await locations.create(panel, config)

    @mcp.tool()
    @tool_policy("application.locations", "write", api="application")
    @require_confirmation(
        lambda p: f"替换地区 {p['location_id']} 的名称与描述为 {p['config']!r}"
    )
    async def application_update_location(
        ctx: Context, location_id: LocationId, config: LocationInput, *, panel
    ) -> dict:
        """替换地区短名称和描述，省略描述将清除。"""
        return await locations.update(panel, location_id, config)

    @mcp.tool()
    @tool_policy("application.locations", "destructive", api="application")
    @require_confirmation(
        lambda p: f"永久删除地区 {p['location_id']}。",
        target=lambda p: str(p["location_id"]),
    )
    async def application_delete_location(
        ctx: Context, location_id: LocationId, *, panel
    ) -> dict:
        """永久删除地区，需先迁走关联节点。"""
        return await locations.delete(panel, location_id)
