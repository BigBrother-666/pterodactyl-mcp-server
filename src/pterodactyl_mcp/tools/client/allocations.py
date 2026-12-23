from fastmcp import Context

from ...api.client import allocations
from ...core.decorators import require_confirmation, tool_policy
from ...models.common import Identifier
from ...models.resources import Allocation, Note
from ...services.capabilities import precheck


def register(mcp):

    @mcp.tool()
    @tool_policy("client.allocations", "read")
    async def client_list_allocations(
        ctx: Context, server_identifier: Identifier, *, panel
    ) -> dict:
        """查询服务器网络地址、端口及主分配。"""
        return await allocations.list_allocations(panel, server_identifier)

    @mcp.tool()
    @tool_policy("client.allocations", "write", preflight=precheck("allocation.create"))
    @require_confirmation(
        lambda p: (
            f"从面板申请一个新的端口分配。 server_identifier={p['server_identifier']!r}"
        )
    )
    async def client_assign_allocation(
        ctx: Context, server_identifier: Identifier, *, panel
    ) -> dict:
        """从面板申请一个新的端口分配。"""
        return await allocations.assign_allocation(panel, server_identifier)

    @mcp.tool()
    @tool_policy("client.allocations", "write", preflight=precheck("allocation.update"))
    @require_confirmation(
        lambda p: (
            f"更新指定端口的用途说明。 server_identifier={p['server_identifier']!r} allocation_id={p['allocation_id']!r} notes={p['notes']!r}"
        )
    )
    async def client_set_allocation_note(
        ctx: Context,
        server_identifier: Identifier,
        allocation_id: Allocation,
        notes: Note,
        *,
        panel,
    ) -> dict:
        """更新指定端口的用途说明。"""
        return await allocations.set_allocation_note(
            panel, server_identifier, allocation_id, notes
        )

    @mcp.tool()
    @tool_policy(
        "client.allocations", "disruptive", preflight=precheck("allocation.update")
    )
    @require_confirmation(
        lambda p: (
            f"更改主网络分配，可能影响连接地址。 server_identifier={p['server_identifier']!r} allocation_id={p['allocation_id']!r}"
        )
    )
    async def client_set_primary_allocation(
        ctx: Context, server_identifier: Identifier, allocation_id: Allocation, *, panel
    ) -> dict:
        """更改主网络分配，可能影响连接地址。"""
        return await allocations.set_primary_allocation(
            panel, server_identifier, allocation_id
        )

    @mcp.tool()
    @tool_policy(
        "client.allocations", "destructive", preflight=precheck("allocation.delete")
    )
    @require_confirmation(
        lambda p: (
            f"释放指定端口分配，已有连接可能中断。 server_identifier={p['server_identifier']!r} allocation_id={p['allocation_id']!r}"
        ),
        target=lambda p: p["server_identifier"],
    )
    async def client_unassign_allocation(
        ctx: Context, server_identifier: Identifier, allocation_id: Allocation, *, panel
    ) -> dict:
        """释放指定端口分配，已有连接可能中断。"""
        return await allocations.unassign_allocation(
            panel, server_identifier, allocation_id
        )
