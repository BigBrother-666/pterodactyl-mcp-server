from fastmcp import Context

from ...api.client import settings
from ...core.decorators import require_confirmation, tool_policy
from ...models.common import Identifier
from ...models.resources import Image, ServerName
from ...services.capabilities import precheck


def register(mcp):

    @mcp.tool()
    @tool_policy("client.settings", "write", preflight=precheck("settings.rename"))
    @require_confirmation(
        lambda p: (
            f"更改服务器显示名称。 server_identifier={p['server_identifier']!r} name={p['name']!r}"
        )
    )
    async def client_rename_server(
        ctx: Context, server_identifier: Identifier, name: ServerName, *, panel
    ) -> dict:
        """更改服务器显示名称。"""
        return await settings.rename_server(panel, server_identifier, name)

    @mcp.tool()
    @tool_policy(
        "client.settings", "destructive", preflight=precheck("settings.reinstall")
    )
    @require_confirmation(
        lambda p: (
            f"重新安装服务器，可能覆盖已有文件并导致停机。 server_identifier={p['server_identifier']!r}"
        ),
        target=lambda p: p["server_identifier"],
    )
    async def client_reinstall_server(
        ctx: Context, server_identifier: Identifier, *, panel
    ) -> dict:
        """重新安装服务器，可能覆盖已有文件并导致停机。"""
        return await settings.reinstall_server(panel, server_identifier)

    @mcp.tool()
    @tool_policy(
        "client.settings", "disruptive", preflight=precheck("startup.docker-image")
    )
    @require_confirmation(
        lambda p: (
            f"更改服务器运行镜像，下次启动生效。 server_identifier={p['server_identifier']!r} image={p['image']!r}"
        )
    )
    async def client_update_docker_image(
        ctx: Context, server_identifier: Identifier, image: Image, *, panel
    ) -> dict:
        """更改服务器运行镜像，下次启动生效。"""
        return await settings.update_docker_image(panel, server_identifier, image)
