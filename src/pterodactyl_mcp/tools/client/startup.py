from fastmcp import Context

from ...api.client import startup
from ...core.decorators import require_confirmation, tool_policy
from ...models.common import Identifier
from ...models.resources import Key, Value
from ...services.capabilities import precheck


def register(mcp):

    @mcp.tool()
    @tool_policy("client.startup", "read")
    async def client_list_variables(
        ctx: Context, server_identifier: Identifier, *, panel
    ) -> dict:
        """查询启动变量名称、编辑权限及规则，隐藏变量值。"""
        return await startup.list_variables(panel, server_identifier)

    @mcp.tool()
    @tool_policy("client.startup", "write", preflight=precheck("startup.update"))
    @require_confirmation(
        lambda p: (
            f"修改启动变量，下次启动时生效。 server_identifier={p['server_identifier']!r} key={p['key']!r} value={p['value']!r}"
        )
    )
    async def client_update_variable(
        ctx: Context, server_identifier: Identifier, key: Key, value: Value, *, panel
    ) -> dict:
        """修改启动变量，下次启动时生效。"""
        return await startup.update_variable(panel, server_identifier, key, value)
