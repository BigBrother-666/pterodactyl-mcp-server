"""离线验证真实联调的传输限制，禁止实际联网。"""

import httpx
import pytest


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "http://panel.test/api/client"),
        ("GET", "http://other.test/api/client"),
        ("GET", "http://panel.test/api/client/servers/1234abcd/files/upload"),
        ("GET", "http://panel.test/api/client/servers/1234abcd/files/contents"),
    ],
)
async def test_live_transport_rejects_unapproved_requests(
    monkeypatch, method, path, panel_transport
):
    async def unexpected_network(*args):
        pytest.fail("联调保护未在请求发送前拦截")

    monkeypatch.setattr(
        httpx.AsyncHTTPTransport, "handle_async_request", unexpected_network
    )
    async with panel_transport(httpx.URL("http://panel.test/")) as transport:
        with pytest.raises(AssertionError, match="只读清单"):
            await transport.handle_async_request(httpx.Request(method, path))
        assert transport.blocked == 1
