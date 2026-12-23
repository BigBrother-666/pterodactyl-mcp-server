"""Wings WebSocket 的连接、认证与限时读取。"""

import asyncio
import json
from collections import deque
from urllib.parse import urlsplit

from websockets.asyncio.client import connect as WebSocketConnect
from websockets.exceptions import WebSocketException

from ..base import Panel, PanelError


class NodeConnection(WebSocketConnect):
    """不跟随升级请求的重定向，避免将节点令牌交给其他目标。"""

    def process_redirect(self, exc: Exception) -> Exception:
        return exc


connect = NodeConnection


async def read_console(panel: Panel, identifier: str, lines: int, seconds: int) -> dict:
    data = (await panel.request("GET", f"/servers/{identifier}/websocket")).get(
        "data", {}
    )
    socket = data.get("socket")
    token = data.get("token")
    if not socket or urlsplit(socket).scheme != "wss" or not token:
        raise PanelError("面板未提供有效的安全控制台连接")
    stream = deque(maxlen=lines)
    count = 0
    authenticated = False
    try:
        # 使用面板签发的短期令牌，不将用户 API Key 传给节点。
        async with asyncio.timeout(seconds):
            async with connect(
                socket,
                proxy=None,
                open_timeout=5,
                close_timeout=1,
                max_size=262144,
                origin=str(panel.http.base_url).rstrip("/"),
            ) as ws:
                await ws.send(json.dumps({"event": "auth", "args": [token]}))
                while True:
                    event = json.loads(await ws.recv())
                    if event.get("event") == "auth success" and not authenticated:
                        authenticated = True
                        await ws.send(json.dumps({"event": "send logs", "args": []}))
                    elif event.get("event") in (
                        "jwt error",
                        "token expired",
                        "auth error",
                    ):
                        raise PanelError("节点拒绝控制台认证")
                    elif authenticated and event.get("event") == "console output":
                        for message in event.get("args", []):
                            for line in str(message).splitlines():
                                stream.append(line.replace(token, "[已隐藏]")[:1024])
                                count += 1
                        if count >= lines:
                            break
    except TimeoutError:
        if not authenticated:
            raise PanelError("控制台连接或认证超时") from None
    except (WebSocketException, OSError, ValueError):
        raise PanelError("控制台通信异常") from None
    return {"lines": list(stream), "limit_reached": count >= lines}
