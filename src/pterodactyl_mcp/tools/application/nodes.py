from fastmcp import Context

from ...api.application import nodes
from ...core.decorators import require_confirmation, tool_policy
from ...models.application import (
    Disk,
    Locations,
    Memory,
    NodeId,
    NodeInput,
    NodeUpdateInput,
)
from ...models.common import Page


def register(mcp):

    @mcp.tool()
    @tool_policy("application.nodes", "read", api="application")
    async def application_list_nodes(ctx: Context, page: Page = 1, *, panel) -> dict:
        """分页列出节点的连接信息和资源上限。"""
        return await nodes.listing(panel, page)

    @mcp.tool()
    @tool_policy("application.nodes", "read", api="application")
    async def application_get_node(ctx: Context, node_id: NodeId, *, panel) -> dict:
        """查询节点端口、数据路径、内存及磁盘容量（MB）。"""
        return await nodes.details(panel, node_id)

    @mcp.tool()
    @tool_policy("application.nodes", "read", api="application")
    async def application_list_deployable_nodes(
        ctx: Context,
        memory: Memory,
        disk: Disk,
        location_ids: Locations = None,
        page: Page = 1,
        *,
        panel,
    ) -> dict:
        """按内存、磁盘及可选地区筛选可部署节点，不预留资源。"""
        return await nodes.deployable(panel, memory, disk, location_ids, page)

    @mcp.tool()
    @tool_policy("application.nodes", "sensitive", api="application")
    @require_confirmation(lambda p: f"读取节点 {p['node_id']} 的 Wings 配置摘要。")
    async def application_get_node_configuration(
        ctx: Context, node_id: NodeId, *, panel
    ) -> dict:
        """读取脱敏的 Wings 端口、TLS 开关和上传限制（MB），不返回令牌。"""
        return await nodes.configuration(panel, node_id)

    @mcp.tool()
    @tool_policy("application.nodes", "write", api="application")
    @require_confirmation(lambda p: f"注册节点 {p['config']!r}")
    async def application_create_node(
        ctx: Context, config: NodeInput, *, panel
    ) -> dict:
        """注册节点并返回节点信息，仍需部署 Wings。"""
        return await nodes.create(panel, config)

    @mcp.tool()
    @tool_policy("application.nodes", "destructive", api="application")
    @require_confirmation(
        lambda p: (
            f"将节点 {p['node_id']} 配置更新为 {p['config']!r}，可能中断全部管理连接或改变数据路径。"
        ),
        target=lambda p: str(p["node_id"]),
    )
    async def application_update_node(
        ctx: Context, node_id: NodeId, config: NodeUpdateInput, *, panel
    ) -> dict:
        """更新节点连接与容量配置，可能中断该节点全部服务器的管理连接。"""
        return await nodes.update(panel, node_id, config)

    @mcp.tool()
    @tool_policy("application.nodes", "destructive", api="application")
    @require_confirmation(
        lambda p: f"永久删除节点 {p['node_id']}。", target=lambda p: str(p["node_id"])
    )
    async def application_delete_node(ctx: Context, node_id: NodeId, *, panel) -> dict:
        """永久删除节点记录，需先迁出服务器。"""
        return await nodes.delete(panel, node_id)
