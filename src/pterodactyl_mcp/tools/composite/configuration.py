from fastmcp import Context

from ...core.decorators import tool_policy
from ...models.common import Identifier
from ...models.composite import OtherIdentifier
from ...services import configuration

_REQUIRED = ("client_get_server", "client_list_allocations", "client_list_variables")


def register(mcp):
    @mcp.tool()
    @tool_policy("composite.configuration", "read", requires=_REQUIRED)
    async def get_server_configuration(
        ctx: Context, server_identifier: Identifier, *, panel
    ) -> dict:
        """查询资源及功能配额、网络端口、启动变量名和可编辑性，隐藏变量值和端口备注。"""
        return await configuration.configuration(panel, server_identifier)

    @mcp.tool()
    @tool_policy("composite.configuration", "read", requires=_REQUIRED)
    async def compare_server_configuration(
        ctx: Context,
        server_identifier: Identifier,
        other_server_identifier: OtherIdentifier,
        *,
        panel,
    ) -> dict:
        """比较两台服务器的配额、端口与启动变量定义。仅返回差异，信息不足时 equal 可为 null。"""
        return await configuration.compare(
            panel, server_identifier, other_server_identifier
        )
