from typing import Annotated

from fastmcp import Context
from pydantic import Field

from ...api.client import api_keys
from ...core.decorators import require_confirmation, tool_policy


def register(mcp):

    @mcp.tool()
    @tool_policy("client.api_keys", "sensitive")
    @require_confirmation(lambda p: "查询账户 API Key 标识和描述，不返回密钥值。 ")
    async def client_list_api_keys(ctx: Context, *, panel) -> dict:
        """查询账户 API Key 标识和描述，不返回密钥值。"""
        return await api_keys.list_api_keys(
            panel,
        )

    @mcp.tool()
    @tool_policy("client.api_keys", "destructive", requires=("client_list_api_keys",))
    @require_confirmation(
        lambda p: (
            f"撤销账户 API Key {p['identifier']}，所有使用该 Key 的连接将失效。请输入标识符确认。"
        ),
        target=lambda p: p["identifier"],
    )
    async def client_delete_api_key(
        ctx: Context,
        identifier: Annotated[
            str,
            Field(
                pattern=r"^[A-Za-z0-9]{16}$",
                description="列表返回的 16 位公开标识符，切勿输入密钥",
            ),
        ],
        *,
        panel,
    ) -> dict:
        """按标识符撤销 API Key，操作不可逆。"""
        return await api_keys.revoke(panel, identifier)
