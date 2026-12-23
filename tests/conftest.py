"""复用真实 Streamable HTTP 传输，面板侧默认使用 MockTransport。"""

import asyncio
import re
from contextlib import asynccontextmanager

import httpx
import pytest
import uvicorn


def pytest_addoption(parser):
    parser.addoption(
        "--live-wings",
        metavar="URL",
        help="显式指定可信 Wings 的 ws 或 wss 根地址，仅 WSS 允许认证",
    )
    parser.addoption(
        "--live-panel", metavar="URL", help="显式启用只读联调，指定可信翼龙面板根地址"
    )


@pytest.fixture
def serve_mcp(unused_tcp_port, monkeypatch):
    for name in ("ALL_PROXY", "HTTP_PROXY", "HTTPS_PROXY"):
        monkeypatch.delenv(name, raising=False)
        monkeypatch.delenv(name.lower(), raising=False)

    @asynccontextmanager
    async def serve(app):
        server = uvicorn.Server(
            uvicorn.Config(
                app, host="127.0.0.1", port=unused_tcp_port, log_level="error"
            )
        )
        task = asyncio.create_task(server.serve())
        try:
            async with asyncio.timeout(5):
                while not server.started:
                    await asyncio.sleep(0.01)

            yield f"http://127.0.0.1:{unused_tcp_port}/mcp"
        finally:
            server.should_exit = True
            await task

    return serve


# 即使误注册了变更工具，也不向真实面板发送写请求或获取签名链接。
READ_PATHS = re.compile(
    r"/api/(?:application/servers|client(?:/account(?:/activity)?|/permissions|"
    r"/servers/[a-zA-Z0-9]{8}(?:/resources|/network/allocations|/backups|/databases|"
    r"/files/list|/schedules|/startup|/activity)?)?)"
)


class ReadOnlyPanel(httpx.AsyncHTTPTransport):
    def __init__(self, base):
        super().__init__(trust_env=False)
        self.base = base
        self.blocked = 0
        self.responses = []

    async def handle_async_request(self, request):
        url = request.url
        if (
            request.method != "GET"
            or url.copy_with(path="/", query=None) != self.base
            or not READ_PATHS.fullmatch(url.path)
        ):
            self.blocked += 1
            raise AssertionError("禁止向面板发送未列入只读清单的请求")
        response = await super().handle_async_request(request)
        self.responses.append(response.status_code)
        return response


@pytest.fixture
def panel_transport():
    return ReadOnlyPanel
