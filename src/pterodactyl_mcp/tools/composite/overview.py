from fastmcp import Context

from ...api.client import servers
from ...core.decorators import tool_policy
from ...models.application import ServerId
from ...models.common import Identifier, Page
from ...models.composite import Pages, Query
from ...services import overview
from ...services.application import map_server
from ...services.overview import server_overview


def register(mcp):
    @mcp.tool()
    @tool_policy(
        "composite.overview",
        "read",
        requires=("client_get_server", "client_get_resources"),
    )
    async def get_server_overview(
        ctx: Context, server_identifier: Identifier, *, panel
    ) -> dict:
        """汇总服务器资源配额和实时用量。"""
        return await server_overview(panel, server_identifier)

    @mcp.tool()
    @tool_policy("composite.overview", "read", requires=("client_get_server",))
    async def get_server_capabilities(
        ctx: Context, server_identifier: Identifier, *, panel
    ) -> dict:
        """查询面板报告的用户权限、安装状态及功能配额。null 表示未知，* 表示全部面板权限。"""
        return await servers.capabilities(panel, server_identifier)

    @mcp.tool()
    @tool_policy(
        "composite.overview",
        "read",
        api="both",
        requires=("application_get_server", "client_get_server"),
    )
    async def map_server_identifier(
        ctx: Context, server_id: ServerId, *, panel
    ) -> dict:
        """用双 Key 将管理端数字 ID 映射为 Client 短标识，完整 UUID 不匹配即失败。"""
        client, application = panel
        return await map_server(client, application, server_id)

    @mcp.tool()
    @tool_policy(
        "composite.overview",
        "read",
        requires=("client_get_server", "client_get_resources"),
    )
    async def diagnose_server(
        ctx: Context, server_identifier: Identifier, *, panel
    ) -> dict:
        """检查暂停、安装、运行状态及内存和磁盘占用，达到配额 90% 时提示，缺失指标标为未知。"""
        return await overview.diagnose(panel, server_identifier)

    @mcp.tool()
    @tool_policy(
        "composite.overview",
        "read",
        requires=("client_list_servers", "client_get_resources"),
    )
    async def list_servers_with_status(ctx: Context, page: Page = 1, *, panel) -> dict:
        """分页查询服务器及实时资源，每次最多并发 4 个查询，失败时保留其他服务器的结果。"""
        return await overview.with_status(panel, page)

    @mcp.tool()
    @tool_policy("composite.overview", "read", requires=("client_list_servers",))
    async def search_server(
        ctx: Context, query: Query, page: Page = 1, max_pages: Pages = 3, *, panel
    ) -> dict:
        """按名称、短标识或 UUID 搜索有权访问的服务器，返回匹配项、查询步骤及续查页 next_page。"""
        return await overview.search(panel, query, page, max_pages)
