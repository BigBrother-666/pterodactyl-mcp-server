"""请求级面板客户端，独立于 MCP。"""

import asyncio

import httpx
from pydantic import SecretStr


class PanelError(Exception):
    pass


class PanelUnavailable(PanelError):
    """面板通信异常，变更可能已执行。"""


class PanelTimeout(PanelUnavailable):
    """面板连接、读取或写入超时，变更可能已执行。"""


class Panel:
    def __init__(self, http: httpx.AsyncClient, kind: str, key: SecretStr):
        self.http = http
        self.kind = kind
        self.key = key

    def build(self, method, path, *, accept="application/json", **kwargs):
        # 独立构造请求，避免连接池中的 Cookie 和默认凭据跨用户传播。
        return httpx.Request(
            method,
            self.http.base_url.join(f"api/{self.kind}{path}"),
            headers={
                "Authorization": "Bearer " + self.key.get_secret_value(),
                "Accept": accept,
                **kwargs.pop("headers", {}),
            },
            **kwargs,
        )

    async def read_bytes(self, path, *, limit, params):
        """按解码后的字节数限制响应，防止大文件占满内存。"""
        req = self.build("GET", path, accept="text/plain", params=params)
        try:
            response = await self.http.send(req, stream=True, follow_redirects=False)
            try:
                if not response.is_success:
                    raise PanelError(f"文件读取失败 HTTP {response.status_code}")
                data = bytearray()
                async for chunk in response.aiter_bytes(8192):
                    data.extend(chunk)
                    if len(data) > limit:
                        return bytes(data[:limit]), True
                return bytes(data), False
            finally:
                await response.aclose()
        except httpx.TimeoutException:
            raise PanelTimeout("文件读取失败") from None
        except httpx.HTTPError:
            raise PanelError("文件读取失败") from None

    async def request(self, method, path="", *, expect_json=False, **kwargs):
        req = self.build(method, path, **kwargs)
        try:
            response = await self.http.send(req, follow_redirects=False)
            # 仅对查询限流退避一次。不能满足较长的 Retry-After 时直接返回错误。
            if method == "GET" and response.status_code == 429:
                delay = response.headers.get("Retry-After", "1")
                if delay in {"0", "1", "2"}:
                    await asyncio.sleep(int(delay))
                    response = await self.http.send(req, follow_redirects=False)
        except httpx.HTTPError as exc:
            error = (
                PanelTimeout
                if isinstance(exc, httpx.TimeoutException)
                else PanelUnavailable
            )
            raise error(
                "面板通信失败，操作结果未知，请查询状态后再决定是否重试"
            ) from None
        if not response.is_success:
            error = (
                PanelUnavailable
                if response.status_code >= 500 or response.status_code == 408
                else PanelError
            )
            raise error(f"面板请求失败 HTTP {response.status_code}")
        if method != "GET" and (not expect_json or not response.content):
            return {"status": "accepted"}
        try:
            data = response.json()
        except ValueError:
            raise PanelError("面板响应无效，请核实操作状态") from None
        if not isinstance(data, dict):
            raise PanelError("面板响应结构不符合预期")
        return data
