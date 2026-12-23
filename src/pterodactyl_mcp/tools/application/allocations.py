from fastmcp import Context

from ...api.application import allocations
from ...core.decorators import require_confirmation, tool_policy
from ...models.application import AllocationId, AllocationInput, NodeId
from ...models.common import Page


def register(mcp):

    @mcp.tool()
    @tool_policy("application.allocations", "read", api="application")
    async def application_list_allocations(
        ctx: Context, node_id: NodeId, page: Page = 1, *, panel
    ) -> dict:
        """分页列出节点 IP、端口、分配 ID 及占用状态。"""
        return await allocations.listing(panel, node_id, page)

    @mcp.tool()
    @tool_policy("application.allocations", "write", api="application")
    @require_confirmation(lambda p: f"为节点 {p['node_id']} 新增分配 {p['config']!r}")
    async def application_create_allocations(
        ctx: Context, node_id: NodeId, config: AllocationInput, *, panel
    ) -> dict:
        """批量添加节点端口分配，返回提交状态。"""
        return await allocations.create(panel, node_id, config)

    @mcp.tool()
    @tool_policy("application.allocations", "destructive", api="application")
    @require_confirmation(
        lambda p: f"删除节点 {p['node_id']} 上的分配 {p['allocation_id']}。",
        target=lambda p: str(p["allocation_id"]),
    )
    async def application_delete_allocation(
        ctx: Context, node_id: NodeId, allocation_id: AllocationId, *, panel
    ) -> dict:
        """删除节点上的空闲端口分配，返回提交状态。"""
        return await allocations.delete(panel, node_id, allocation_id)
