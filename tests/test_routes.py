"""将公开工具经实际 MCP 协议发送到模拟面板，核对官方 v1 路由。"""

import json
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import pytest
from fastmcp import Client
from pydantic import SecretStr

from pterodactyl_mcp.api.client import console
from pterodactyl_mcp.config import Settings
from pterodactyl_mcp.core import binding
from pterodactyl_mcp.server import create_server

UUID = "904df120-a66f-4375-a4ae-40eedbeae630"
SERVER = "1234abcd"
ROUTES = json.loads(Path(__file__).with_name("client_routes.json").read_text())


class Socket:
    def __init__(self):
        self.sent = []
        self.closed = False

    async def send(self, body):
        self.sent.append(json.loads(body))

    async def recv(self):
        if len(self.sent) == 1:
            return '{"event":"auth success"}'
        return '{"event":"console output","args":["test","done"]}'


@pytest.fixture
def socket(monkeypatch):
    ws = Socket()

    @asynccontextmanager
    async def connection(url, **kwargs):
        assert url == "wss://node.test/ws"
        try:
            yield ws
        finally:
            ws.closed = True

    monkeypatch.setattr(console, "connect", connection)
    return ws


def handle(req):
    path = req.url.path
    if path.endswith("/resources"):
        return httpx.Response(200, json={"attributes": {"current_state": "running"}})
    if path.endswith("/files/contents"):
        return httpx.Response(200, content=b"test")
    if path.endswith("/websocket"):
        return httpx.Response(
            200, json={"data": {"socket": "wss://node.test/ws", "token": "fake"}}
        )
    if path.endswith(("/upload", "/download")):
        return httpx.Response(
            200, json={"attributes": {"url": "https://node.test/link"}}
        )
    if path.endswith(("/list", "/databases", "/startup")) and req.method == "GET":
        return httpx.Response(
            200,
            json={
                "data": [
                    {
                        "attributes": {
                            "name": "sample",
                            "password": "hidden",
                            "server_value": "hidden",
                        }
                    }
                ]
            },
        )
    if path.endswith("/schedules/1"):
        return httpx.Response(
            200,
            json={
                "attributes": {
                    "id": 1,
                    "name": "test",
                    "relationships": {"tasks": {"data": []}},
                }
            },
        )
    return httpx.Response(
        200,
        json={
            "attributes": {
                "uuid": UUID,
                "feature_limits": {"backups": 1},
                "name": "test",
            },
            "data": [],
        },
    )


async def test_routes(socket, monkeypatch):
    calls = []

    def mock(req):
        calls.append(req)
        return handle(req)

    monkeypatch.setattr(binding, "key_for", lambda _: SecretStr("test"))
    app = create_server(
        "https://panel.test",
        Settings.model_validate(
            {"security": {"elicitation_enabled": False, "allow_sensitive_reads": True}}
        ),
        httpx.MockTransport(mock),
    )
    values = {
        "server_identifier": SERVER,
        "identifier": "abcdefghijklmnop",
        "database_id": "abc",
        "allocation_id": 1,
        "user_uuid": UUID,
        "backup_uuid": UUID,
        "task_id": 2,
        "schedule_id": 1,
        "lines": 2,
        "root": "/",
        "path": "/test",
        "name": "test",
        "image": "image:1",
        "mode": "644",
        "new_name": "other",
        "names": ["test"],
        "content": "after",
        "url": "https://cdn.test/file",
        "key": "EXAMPLE",
        "value": "1",
        "notes": "note",
        "signal": "start",
        "command": "say hello",
        "permissions": ["control.start"],
        "email": "a@example.com",
        "database": "demo",
        "remote": "%",
        "config": {"name": "test"},
        "task": {"action": "power", "payload": "start"},
        "public_key": "ssh-ed25519 test",
        "fingerprint": "example",
    }
    async with Client(app) as client:
        schemas = {tool.name: tool.input_schema for tool in await client.list_tools()}
        assert {name for name in schemas if name.startswith("client_")} == set(ROUTES)
        for name, route in ROUTES.items():
            calls.clear()
            args = {k: values[k] for k in schemas[name]["properties"] if k in values}
            result = await client.call_tool(name, args, raise_on_error=False)
            assert not result.is_error, (name, result)
            req = calls[-1]
            expected = route.format(
                server=SERVER,
                backup=UUID,
                subuser=UUID,
                database="abc",
                schedule=1,
                task=2,
                allocation=1,
                api_key=values["identifier"],
            )
            assert f"{req.method} {req.url.path}" == expected, name
            assert req.headers["authorization"] == "Bearer test"
            if name in ("client_list_variables", "client_list_databases"):
                assert "hidden" not in str(result)
            if name == "client_read_console":
                assert result.data["lines"] == ["test", "done"]
                assert socket.closed and socket.sent == [
                    {"event": "auth", "args": ["fake"]},
                    {"event": "send logs", "args": []},
                ]
            if name == "client_rename_file":
                assert json.loads(req.content) == {
                    "root": "/",
                    "files": [{"from": "test", "to": "other"}],
                }
            if name == "client_chmod_files":
                assert json.loads(req.content)["files"] == [
                    {"file": "test", "mode": 644}
                ]
            if name == "client_write_file":
                assert req.url.params["file"] == "/test" and req.content == b"after"


@pytest.mark.parametrize("failure", ["timeout", "error"])
async def test_console_closes(socket, failure):
    from pterodactyl_mcp.api.base import Panel, PanelError

    async def recv():
        if failure == "error":
            return '{"event":"auth error"}'
        raise TimeoutError

    socket.recv = recv
    async with httpx.AsyncClient(
        base_url="https://panel.test", transport=httpx.MockTransport(handle)
    ) as http:
        with pytest.raises(PanelError, match="认证"):
            await console.read_console(
                Panel(http, "client", SecretStr("test")), SERVER, 10, 1
            )
    assert socket.closed


@pytest.mark.parametrize(
    "action,payload", [("power", "kill"), ("backup", ""), ("command", "say hello")]
)
async def test_schedule_cannot_bypass_filters(action, payload):
    from pterodactyl_mcp.api.base import PanelError
    from pterodactyl_mcp.services.schedules import plan_preview

    class FakePanel:
        async def request(self, *args):
            item = {"attributes": {"id": 1, "action": action, "payload": payload}}
            return {
                "attributes": {
                    "name": "test",
                    "relationships": {"tasks": {"data": [item]}},
                }
            }

    check = plan_preview({"client_server_power"}, ["restart"])
    with pytest.raises(PanelError):
        await check(FakePanel(), {"server_identifier": SERVER, "schedule_id": 1})


def test_file_policies():
    from pterodactyl_mcp.registry import Registry
    from pterodactyl_mcp.registry.modules import register

    selection = Registry(
        Settings.model_validate(
            {"security": {"read_only": True, "allow_sensitive_reads": True}}
        )
    )
    register(selection)
    names = selection.select()
    assert "client_read_file" in names and "client_download_file" in names
    assert not names.intersection(
        {
            "client_upload_file",
            "client_write_file",
            "client_create_ssh_key",
            "client_delete_api_key",
        }
    )
