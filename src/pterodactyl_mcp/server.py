import logging
from contextlib import asynccontextmanager

import httpx
from fastmcp import FastMCP
from starlette.responses import PlainTextResponse

from .config import Settings
from .config.settings import Runtime
from .core.binding import publish_tool
from .core.confirmation import Confirmations
from .registry import Registry
from .registry.modules import register


def create_server(url, settings=None, transport=None):
    settings = settings or Settings.load()
    http = httpx.AsyncClient(
        base_url=url, transport=transport, trust_env=False, timeout=15
    )

    @asynccontextmanager
    async def lifespan(server):
        async with http:
            yield {}

    mcp = FastMCP(
        "Pterodactyl",
        lifespan=lifespan,
        strict_input_validation=True,
        mask_error_details=True,
    )

    @mcp.custom_route("/health", methods=["GET"], include_in_schema=False)
    async def health(request):
        # 只检测本地 HTTP 服务，探针不能代替用户调用面板。
        return PlainTextResponse("ok")

    if not settings.security.elicitation_enabled:
        logging.getLogger(__name__).warning("已关闭用户征询，获授权的变更将直接执行")
    confirmations = Confirmations()
    registry = Registry(settings)
    register(registry)
    for name in sorted(registry.select()):
        publish_tool(mcp, registry.functions[name], http, settings, confirmations)
    return mcp


def main():
    runtime = Runtime.from_env()
    create_server(str(runtime.panel_url)).run(
        transport="http", host=runtime.host, port=8000
    )
