from typing import Annotated, Literal

from fastmcp import Context
from pydantic import Field

from ...api.client import servers
from ...core.decorators import require_confirmation, tool_policy
from ...models.common import Identifier, Page
from ...services.capabilities import precheck


def register(mcp):
    signals = Literal[
        tuple(mcp.settings.tools.options.client_server_power.allowed_signals)
    ]

    @mcp.tool()
    @tool_policy("client.servers", "read")
    async def client_list_servers(ctx: Context, page: Page = 1, *, panel) -> dict:
        """分页列出当前用户可访问的服务器和短标识符。"""
        return await servers.list_servers(panel, page)

    @mcp.tool()
    @tool_policy("client.servers", "read")
    async def client_get_server(
        ctx: Context, server_identifier: Identifier, *, panel
    ) -> dict:
        """查询服务器基本信息和资源配额，不返回环境变量。"""
        return await servers.details(panel, server_identifier)

    @mcp.tool()
    @tool_policy("client.resources", "read")
    async def client_get_resources(
        ctx: Context, server_identifier: Identifier, *, panel
    ) -> dict:
        """查询运行状态、CPU 使用率及内存和磁盘用量（字节）。"""
        return await servers.resources(panel, server_identifier)

    @mcp.tool()
    @tool_policy("client.power", "disruptive", preflight=precheck("power"))
    @require_confirmation(
        lambda p: (
            f"服务器 {p['server_identifier']} 电源动作 {p['signal']}。停机将断开玩家，强制终止可能丢失数据。"
        ),
        target=lambda p: p["server_identifier"] if p["signal"] == "kill" else None,
    )
    async def client_server_power(
        ctx: Context,
        server_identifier: Identifier,
        signal: Annotated[
            signals,
            Field(description="start 启动、stop 停机、restart 重启、kill 强制终止"),
        ],
        *,
        panel,
    ) -> dict:
        """提交电源操作，accepted 仅表示面板已接收。"""
        return await servers.power(panel, server_identifier, signal)

    @mcp.tool()
    @tool_policy("client.console", "disruptive", preflight=precheck("control.console"))
    @require_confirmation(
        lambda p: f"向服务器 {p['server_identifier']} 发送控制台指令 {p['command']!r}"
    )
    async def client_send_command(
        ctx: Context,
        server_identifier: Identifier,
        command: Annotated[
            str,
            Field(
                pattern=r"^[^\r\n]+$",
                max_length=512,
                description="单行游戏控制台命令，请勿包含密钥",
            ),
        ],
        *,
        panel,
    ) -> dict:
        """发送游戏控制台命令，返回提交状态，不返回控制台输出。"""
        return await servers.command(panel, server_identifier, command)

    @mcp.tool()
    @tool_policy("client.servers", "read")
    async def client_server_activity(
        ctx: Context, server_identifier: Identifier, page: Page = 1, *, panel
    ) -> dict:
        """分页查看服务器活动类型和时间。"""
        return await servers.server_activity(panel, server_identifier, page)
