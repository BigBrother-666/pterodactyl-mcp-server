import logging
from contextlib import asynccontextmanager, nullcontext

import httpx
from fastmcp import FastMCP
from starlette.responses import PlainTextResponse

from .config import Settings
from .config.settings import Runtime
from .core.binding import publish_tool
from .core.confirmation import Confirmations
from .core.observability import ToolMonitoring
from .core.observability import logger as monitoring_logger
from .registry import Registry
from .registry.modules import register


def create_server(url, settings=None, transport=None):
    settings = settings or Settings.load()
    registry = Registry(settings)
    register(registry)
    enabled_tools = registry.select()
    monitoring = None
    if settings.observability.enabled:
        monitoring = ToolMonitoring(
            settings.observability,
            enabled_tools,
            {
                name
                for name in enabled_tools
                if registry.functions[name].policy.module.startswith("composite.")
            },
        )
    http = httpx.AsyncClient(
        base_url=url, transport=transport, trust_env=False, timeout=15
    )

    @asynccontextmanager
    async def lifespan(server):
        async with http, monitoring.listen() if monitoring else nullcontext():
            yield {}

    mcp = FastMCP(
        "Pterodactyl",
        lifespan=lifespan,
        strict_input_validation=True,
        mask_error_details=True,
    )
    if monitoring:
        mcp.add_middleware(monitoring)

    @mcp.custom_route("/health", methods=["GET"], include_in_schema=False)
    async def health(request):
        # 只检测本地 HTTP 服务，探针不能代替用户调用面板。
        return PlainTextResponse("ok")

    if not settings.security.elicitation_enabled:
        logging.getLogger(__name__).warning("已关闭用户征询，获授权的变更将直接执行")
    confirmations = Confirmations()
    for name in sorted(enabled_tools):
        publish_tool(mcp, registry.functions[name], http, settings, confirmations)
    return mcp


def main():
    runtime = Runtime.from_env()
    settings = Settings.load()
    if settings.observability.enabled:
        monitoring_logger.addHandler(logging.StreamHandler())
        monitoring_logger.setLevel(logging.INFO)
        monitoring_logger.propagate = False
    create_server(str(runtime.panel_url), settings=settings).run(
        transport="http", host=runtime.host, port=8000
    )
