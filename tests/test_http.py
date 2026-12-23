import asyncio

import httpx
import pytest
from fastmcp import Client
from fastmcp.client.elicitation import ElicitResult
from fastmcp.client.transports import StreamableHttpTransport

from pterodactyl_mcp.config import Settings
from pterodactyl_mcp.server import create_server

BACKUP_ID = "904df120-a66f-4375-a4ae-40eedbeae630"
BACKUPS = "/api/client/servers/1234abcd/backups"


@pytest.fixture
async def panel(serve_mcp, request):
    calls = []

    def mock(req):
        if req.url.path.endswith("/files/list"):
            return httpx.Response(
                200,
                json={"data": [{"attributes": {"name": "test.txt", "is_file": True}}]},
            )
        if req.url.path.endswith("/files/contents"):
            return httpx.Response(200, content=client.raw)
        if req.method == "GET" and req.url.path == "/api/client/servers/1234abcd":
            return httpx.Response(
                200,
                json={
                    "attributes": {
                        "uuid": "1234abcd-1234-1234-1234-123456789abc",
                        "name": "test",
                        "feature_limits": {
                            "backups": 0
                            if req.headers["authorization"] == "Bearer zero"
                            else 1
                        },
                    }
                },
            )
        calls.append((req.url.path, req.headers["authorization"], req.content))
        if req.headers["authorization"] == "Bearer bad":
            return httpx.Response(403)
        if req.url.path == BACKUPS and req.method == "POST":
            return httpx.Response(200, json={"attributes": {"uuid": BACKUP_ID}})
        if req.url.path == BACKUPS + "/" + BACKUP_ID and req.method == "GET":
            key = req.headers["authorization"]
            return httpx.Response(
                200,
                json={
                    "attributes": {
                        "uuid": BACKUP_ID,
                        "completed_at": None
                        if key == "Bearer slow"
                        else "2026-12-22T00:00:00Z",
                        "is_successful": key != "Bearer failed",
                    }
                },
            )
        if req.url.path.endswith("/download"):
            return httpx.Response(
                200, json={"attributes": {"url": "https://panel.test/fake"}}
            )
        if req.url.path.endswith("/lock"):
            return httpx.Response(200, json={"attributes": {"is_locked": True}})
        if req.method in ("POST", "DELETE"):
            return httpx.Response(204)
        return httpx.Response(200, json={"data": []})

    app = create_server(
        "https://panel.test",
        Settings.model_validate(getattr(request, "param", {})),
        httpx.MockTransport(mock),
    ).http_app()
    async with serve_mcp(app) as url:

        def client(key=None, admin=None, action="decline", mode="legacy", target=None):
            async def handler(message, response_type, params, context):
                client.prompts.append(message)
                if key == "changed":
                    client.raw = b"changed"
                return ElicitResult(
                    action=action,
                    content={"approved": True, **({"target": target} if target else {})}
                    if action == "accept"
                    else None,
                )

            headers = {}
            if key:
                headers["X-Pterodactyl-Client-Key"] = key
            if admin:
                headers["X-Pterodactyl-Application-Key"] = admin
            return Client(
                StreamableHttpTransport(url, headers=headers),
                mode=mode,
                elicitation_handler=handler,
                timeout=6,
            )

        client.prompts = []
        client.raw = b"before"
        yield client, calls


async def test_keys(panel):
    client, calls = panel

    async def check(key, admin):
        async with client(key, admin) as c:
            names = {x.name for x in await c.list_tools()}
            assert ("client_list_servers" in names) == bool(key)
            assert ("application_list_servers" in names) == bool(admin)
            for name, value in [
                ("client_list_servers", key),
                ("application_list_servers", admin),
            ]:
                res = await c.call_tool(name, {}, raise_on_error=False)
                assert res.is_error == (not value or value == "bad"), res

    await asyncio.gather(
        check("alice", None),
        check(None, "bob"),
        check("charlie", "dave"),
        check("bad", None),
        check(None, None),
    )
    assert sorted((path, key) for path, key, _ in calls) == sorted(
        [("/api/client", "Bearer " + k) for k in ("alice", "charlie", "bad")]
        + [("/api/application/servers", "Bearer " + k) for k in ("bob", "dave")]
    )


async def test_power(panel):
    client, calls = panel
    for action in ["decline", "cancel", "accept"]:
        async with client("alice", action=action) as c:
            r = await c.call_tool(
                "client_server_power",
                {"server_identifier": "1234abcd", "signal": "restart"},
                raise_on_error=False,
            )
            assert r.is_error == (action != "accept"), r
            assert len(calls) == int(action == "accept")
    assert calls == [
        ("/api/client/servers/1234abcd/power", "Bearer alice", b'{"signal":"restart"}')
    ]


@pytest.mark.parametrize("action", ["accept", "decline", "cancel"])
async def test_modern_approval(panel, action):
    client, calls = panel
    async with client("alice", action=action, mode="2026-07-28") as c:
        result = await c.call_tool(
            "client_server_power",
            {"server_identifier": "1234abcd", "signal": "restart"},
            raise_on_error=False,
        )
        assert result.is_error == (action != "accept"), result
        assert len(calls) == int(action == "accept")


@pytest.mark.parametrize(
    "panel",
    [
        {
            "security": {"elicitation_enabled": False},
            "tools": {
                "client": {"backups": False},
                "options": {
                    "client_server_power": {"allowed_signals": ["restart", "start"]}
                },
            },
        }
    ],
    indirect=True,
)
async def test_deployment_policy(panel):
    client, calls = panel
    async with client("alice") as c:
        schemas = {x.name: x.input_schema for x in await c.list_tools()}
        assert not any("backup" in name for name in schemas)
        props = schemas["client_server_power"]["properties"]
        assert set(props) == {"server_identifier", "signal"}
        assert set(props["signal"]["enum"]) == {"restart", "start"}
        for name, extra in [
            ("client_create_backup", {}),
            ("backup_and_restart", {}),
            ("client_server_power", {"signal": "kill"}),
            ("client_server_power", {"signal": "restart", "confirm": True}),
        ]:
            result = await c.call_tool(
                name, {"server_identifier": "1234abcd", **extra}, raise_on_error=False
            )
            assert result.is_error
        assert not calls
        await c.call_tool(
            "client_server_power",
            {"server_identifier": "1234abcd", "signal": "restart"},
        )
        assert len(calls) == 1


@pytest.mark.parametrize(
    ("tool", "params", "suffix", "body"),
    [
        (
            "client_write_file",
            {"path": "/example.txt", "content": "测试"},
            "files/write",
            "测试".encode(),
        ),
        (
            "client_send_command",
            {"command": "say hello"},
            "command",
            b'{"command":"say hello"}',
        ),
    ],
)
async def test_mutations(panel, tool, params, suffix, body):
    client, calls = panel
    for action in ["decline", "accept"]:
        async with client("alice", action=action) as c:
            result = await c.call_tool(
                tool, {"server_identifier": "1234abcd", **params}, raise_on_error=False
            )
            assert result.is_error == (action != "accept")
            assert len(calls) == int(action == "accept")
    assert calls == [(f"/api/client/servers/1234abcd/{suffix}", "Bearer alice", body)]


@pytest.mark.parametrize("key", ["ok", "slow", "failed", "zero"])
async def test_maintenance(panel, key):
    client, calls = panel
    async with client(key, mode="auto", action="accept") as c:
        result = await c.call_tool(
            "backup_and_restart",
            {"server_identifier": "1234abcd", "timeout_seconds": 1},
            raise_on_error=False,
        )
        if key == "zero":
            assert result.is_error and not calls and not client.prompts
            return
        assert not result.is_error, result
        assert len(client.prompts) == 1
        assert result.data["status"] == (
            "accepted" if key == "ok" else "partial_success"
        )
        paths = [x[0] for x in calls]
        assert paths[:2] == [BACKUPS, BACKUPS + "/" + BACKUP_ID]
        assert paths[2:] == (
            ["/api/client/servers/1234abcd/power"] if key == "ok" else []
        )


@pytest.mark.parametrize(
    "panel", [{"security": {"allow_sensitive_reads": True}}], indirect=True
)
async def test_backup_tools(panel):
    client, calls = panel
    args = {"server_identifier": "1234abcd", "backup_uuid": BACKUP_ID}
    async with client("alice", mode="auto", target="wrong", action="accept") as c:
        for name in ["client_restore_backup", "client_delete_backup"]:
            result = await c.call_tool(name, args, raise_on_error=False)
            assert result.is_error
        assert not calls
    async with client("alice", mode="auto", target="1234abcd", action="accept") as c:
        for name in ["client_restore_backup", "client_delete_backup"]:
            await c.call_tool(name, args)
    async with client("alice", action="accept") as c:
        for name in [
            "client_toggle_backup_lock",
            "client_download_backup",
            "client_get_backup",
        ]:
            await c.call_tool(name, args)
        assert (
            await c.call_tool(
                "get_server_capabilities", {"server_identifier": "1234abcd"}
            )
        ).data["feature_limits"] == {"backups": 1}
    assert calls[0][2] == b'{"truncate":false}'
    assert [item[0] for item in calls] == [
        BACKUPS + "/" + BACKUP_ID + suffix
        for suffix in ("/restore", "", "/lock", "/download", "")
    ]


@pytest.mark.parametrize("mode", ["legacy", "2026-07-28"])
async def test_file_conflict(panel, mode):
    client, calls = panel
    async with client("changed", mode=mode, action="accept") as c:
        args = {
            "server_identifier": "1234abcd",
            "path": "/test.txt",
            "content": "after",
        }
        result = await c.call_tool("client_write_file", args, raise_on_error=False)
        assert result.is_error and len(client.prompts) == 1 and not calls
        for extra in [{"expected_version": "missing"}, {"path": "/../file"}]:
            result = await c.call_tool(
                "client_write_file", args | extra, raise_on_error=False
            )
            assert result.is_error and len(client.prompts) == 1 and not calls


@pytest.mark.parametrize(
    "panel", [{"security": {"allow_sensitive_reads": True}}], indirect=True
)
async def test_read_file(panel):
    client, calls = panel
    client.raw = ("a\n" + "中" * 30000).encode()
    async with client("alice", action="accept") as c:
        args = {"server_identifier": "1234abcd", "path": "/test.txt", "start": 2}
        result = await c.call_tool("client_read_file", args)
        assert result.data["truncated"] and result.data["version"] is None
        assert result.data["content"] == "中" * ((65536 - 2) // 3)
        assert not calls
