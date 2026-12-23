from typing import Annotated

from fastmcp import Context
from pydantic import Field

from ...api.client import console
from ...core.decorators import require_confirmation, tool_policy
from ...models.common import Identifier
from ...services.capabilities import precheck


def register(mcp):
    @mcp.tool()
    @tool_policy(
        "client.websocket", "sensitive", preflight=precheck("websocket.connect")
    )
    @require_confirmation(
        lambda p: (
            f"从服务器 {p['server_identifier']} 读取最多 {p['lines']} 行控制台输出，最长 {p['seconds']} 秒。日志可能含敏感信息。"
        )
    )
    async def client_read_console(
        ctx: Context,
        server_identifier: Identifier,
        lines: Annotated[
            int,
            Field(ge=1, le=100, description="最多保留的日志行数，每行至多 1024 字符"),
        ] = 30,
        seconds: Annotated[
            int, Field(ge=1, le=15, description="连接、认证及收集日志的总秒数")
        ] = 5,
        *,
        panel,
    ) -> dict:
        """短时连接 Wings 获取日志片段，返回后关闭连接，不返回认证令牌。"""
        return await console.read_console(panel, server_identifier, lines, seconds)
