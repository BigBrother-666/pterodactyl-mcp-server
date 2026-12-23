"""通过本地 Streamable HTTP 验证组合工具，所有面板请求均由 MockTransport 接收。"""

import asyncio
import json
from collections import Counter
from hashlib import sha256

import httpx
import pytest
from fastmcp import Client
from fastmcp.client.elicitation import ElicitResult
from fastmcp.client.transports import StreamableHttpTransport

from pterodactyl_mcp.config import Settings
from pterodactyl_mcp.server import create_server

IDS = [f"abcde{i:03d}" for i in range(8)]
ONE = {"server_identifier": IDS[0]}
WRITE = {**ONE, "path": "/server.properties", "content": "online-mode=true"}
ACTIONS = [
    {"server_identifier": identifier, "signal": "stop" if i else "restart"}
    for i, identifier in enumerate(IDS)
]


class PanelStub:
    def __init__(self):
        self.calls = Counter()
        self.writes = []
        self.prompts = []
        self.active = self.peak = 0
        self.states = [("running", 5000)]
        self.raw = b"before"
        self.fail = {}
        self.permissions = {}
        self.replace = False
        self.corrupt = False
        self.on_confirm = None
        self.throttle = False
        self.memory = {}

    def attrs(self, identifier):
        suffix = "1" if self.replace else "0"
        return {
            "identifier": identifier,
            "uuid": identifier + "-0000-0000-0000-00000000000" + suffix,
            "name": "Demo " + identifier,
            "is_suspended": False,
            "is_installing": False,
            "limits": {
                "memory": self.memory.get(identifier, 100),
                "disk": 0,
                "password": "hidden",
            },
            "feature_limits": {"databases": 1},
            "environment": "hidden",
        }

    async def __call__(self, req):
        assert req.headers["authorization"] == "Bearer client"
        self.active += 1
        self.peak = max(self.peak, self.active)
        try:
            await asyncio.sleep(0.002)
            path = req.url.path
            self.calls[path] += 1
            if req.method != "GET":
                self.writes.append((path, req.content))
            if path in self.fail:
                code = self.fail[path]
                if code == "timeout":
                    raise httpx.ReadTimeout("hidden")
                return httpx.Response(
                    code, json={"message": "hidden"}, headers={"retry-after": "0"}
                )
            if path == "/api/client":
                if self.throttle and self.calls[path] == 1:
                    return httpx.Response(429, headers={"retry-after": "0"})
                page = int(req.url.params["page"])
                return httpx.Response(
                    200,
                    json={
                        "data": [
                            {"attributes": self.attrs(i)}
                            for i in (IDS if page == 1 else ["ffffff02"])
                        ],
                        "meta": {
                            "pagination": {
                                "current_page": page,
                                "total_pages": 3,
                                "links": {"next": "hidden"},
                            }
                        },
                    },
                )
            identifier = path.split("/")[4]
            if path.endswith("/resources"):
                state, uptime = self.states[0]
                if len(self.states) > 1:
                    self.states.pop(0)
                return httpx.Response(
                    200,
                    json={
                        "attributes": {
                            "current_state": state,
                            "resources": {
                                "memory_bytes": 95 * 1024**2,
                                "disk_bytes": 800,
                                "uptime": uptime,
                                "token": "hidden",
                            },
                        }
                    },
                )
            if path.endswith("/network/allocations"):
                return httpx.Response(
                    200,
                    json={
                        "data": [
                            {
                                "attributes": {
                                    "port": 25565,
                                    "ip": "192.0.2.1",
                                    "notes": "hidden",
                                    "is_default": True,
                                }
                            }
                        ]
                    },
                )
            if path.endswith("/startup"):
                return httpx.Response(
                    200,
                    json={
                        "data": [
                            {
                                "attributes": {
                                    "env_variable": "VERSION",
                                    "is_editable": True,
                                    "server_value": "hidden",
                                    "rules": "hidden",
                                }
                            }
                        ]
                    },
                )
            if path.endswith("/files/list"):
                return httpx.Response(
                    200,
                    json={
                        "data": [
                            {
                                "attributes": {
                                    "name": "server.properties",
                                    "is_file": True,
                                }
                            }
                        ]
                    },
                )
            if path.endswith("/files/contents"):
                return httpx.Response(200, content=self.raw)
            if path.endswith("/files/write"):
                assert req.url.params["file"] == WRITE["path"]
                self.raw = b"changed" if self.corrupt else req.content
                return httpx.Response(204)
            if path.endswith("/power"):
                return httpx.Response(204)
            assert path.endswith("/" + identifier)
            return httpx.Response(
                200,
                json={
                    "attributes": self.attrs(identifier),
                    "meta": {
                        "user_permissions": self.permissions.get(identifier, ["*"])
                    },
                },
            )
        finally:
            self.active -= 1


@pytest.fixture
async def mock_panel(serve_mcp, request):
    panel = PanelStub()
    settings = Settings.model_validate(getattr(request, "param", {}))
    app = create_server(
        "https://panel.test", settings, httpx.MockTransport(panel)
    ).http_app()
    async with serve_mcp(app) as url:

        def connect(mode="legacy", target=None, action="accept"):
            async def handler(message, response_type, params, context):
                panel.prompts.append(message)
                if panel.on_confirm:
                    panel.on_confirm()
                content = {"approved": True}
                if target:
                    content["target"] = target
                return ElicitResult(
                    action=action, content=content if action == "accept" else None
                )

            return Client(
                StreamableHttpTransport(
                    url, headers={"X-Pterodactyl-Client-Key": "client"}
                ),
                mode=mode,
                elicitation_handler=handler,
            )

        yield panel, connect


def path(index, suffix):
    return f"/api/client/servers/{IDS[index]}/{suffix}"


async def test_queries(mock_panel):
    panel, connect = mock_panel
    panel.throttle = True
    async with connect() as client:
        search = await client.call_tool(
            "search_server", {"query": "DEMO", "max_pages": 2}
        )
        assert search.data["next_page"] == 3 and len(search.data["servers"]) == 9
        assert panel.calls["/api/client"] == 3 and "hidden" not in str(search)
        status = await client.call_tool("diagnose_server", ONE)
        assert status.data["usage_percent"] == {"memory": 95}
        assert len(status.data["findings"]) == 1 and "hidden" not in str(status)
        panel.fail[path(2, "resources")] = 403
        result = await client.call_tool("list_servers_with_status", {})
        assert result.data["status"] == "partial_success"
        assert [s["identifier"] for s in result.data["servers"]] == IDS
        assert result.data["servers"][2]["resources"] is None
        assert "hidden" not in str(result) and panel.peak == 4
        overview = await client.call_tool(
            "get_server_overview", {"server_identifier": IDS[2]}
        )
        assert (
            overview.data["status"] == "partial_success"
            and overview.data["resources"] is None
        )
        assert overview.data["server"]["identifier"] == IDS[2]
        assert panel.active == 0 and not panel.writes and not panel.prompts


async def test_configuration(mock_panel):
    panel, connect = mock_panel
    args = {**ONE, "other_server_identifier": IDS[1]}
    async with connect() as client:
        config = await client.call_tool("get_server_configuration", ONE)
        assert config.data["variables"] == {"VERSION": True} and "hidden" not in str(
            config
        )
        result = await client.call_tool("compare_server_configuration", args)
        assert result.data["equal"] is True and result.data["differences"] == {}
        panel.memory[IDS[1]] = 200
        diff = await client.call_tool("compare_server_configuration", args)
        assert diff.data["equal"] is False
        assert set(diff.data["differences"]) == {"quotas"}
        assert diff.data["differences"]["quotas"]["right"]["limits"]["memory"] == 200
        panel.memory.clear()
        panel.fail[path(1, "startup")] = 403
        result = await client.call_tool("compare_server_configuration", args)
        assert result.data["equal"] is None and result.data["unavailable"] == [
            "variables"
        ]
        assert result.data["status"] == "partial_success" and "hidden" not in str(
            result
        )
        assert not panel.writes and not panel.prompts


@pytest.mark.parametrize("mode", ["legacy", "2026-07-28"])
async def test_batch(mock_panel, mode):
    panel, connect = mock_panel
    panel.fail[path(1, "power")] = 403
    panel.fail[path(2, "power")] = "timeout"
    panel.fail[path(3, "power")] = 429
    async with connect(mode) as client:
        result = await client.call_tool("batch_server_power", {"actions": ACTIONS})
        assert result.data["status"] == "partial_success"
        assert [step["status"] for step in result.data["steps"]] == [
            "accepted",
            "failed",
            "unknown",
            "failed",
        ] + ["accepted"] * 4
        assert len(panel.prompts) == 1 and all(i in panel.prompts[0] for i in IDS)
        assert len(panel.writes) == len(IDS) and panel.peak == 4
        assert all(panel.calls[path(i, "power")] == 1 for i in range(len(IDS)))
        assert "hidden" not in str(result)
        assert {p: json.loads(data)["signal"] for p, data in panel.writes} == {
            path(i, "power"): item["signal"] for i, item in enumerate(ACTIONS)
        }


@pytest.mark.parametrize("mode", ["legacy", "2026-07-28"])
async def test_batch_strong(mock_panel, mode):
    panel, connect = mock_panel
    args = {"actions": [{**ONE, "signal": "kill"}, ACTIONS[1]]}
    for target in [IDS[0], ",".join(IDS[:2])]:
        async with connect(mode, target) as client:
            result = await client.call_tool(
                "batch_server_power", args, raise_on_error=False
            )
            assert result.is_error == (target == IDS[0])
            assert len(panel.writes) == (0 if result.is_error else 2)
    assert len(panel.prompts) == 2


async def test_batch_rejected_before_write(mock_panel):
    panel, connect = mock_panel
    async with connect() as client:
        schema = next(
            t.input_schema
            for t in await client.list_tools()
            if t.name == "batch_server_power"
        )
        assert set(schema["properties"]) == {"actions"}
        for args in (
            {"actions": [ACTIONS[0], ACTIONS[0]]},
            {"actions": []},
            {"actions": ACTIONS, "plan": {}},
            {"actions": [{**ONE, "signal": "start", "confirm": True}]},
        ):
            assert (
                await client.call_tool("batch_server_power", args, raise_on_error=False)
            ).is_error
        assert not panel.calls
        panel.permissions[IDS[1]] = ["control.start"]
        assert (
            await client.call_tool(
                "batch_server_power", {"actions": ACTIONS}, raise_on_error=False
            )
        ).is_error
        assert not panel.prompts and not panel.writes


@pytest.mark.parametrize("mode", ["legacy", "2026-07-28"])
@pytest.mark.parametrize("change", ["identity", "file"])
async def test_snapshot_changed(mock_panel, mode, change):
    panel, connect = mock_panel
    if change == "identity":
        panel.on_confirm = lambda: setattr(panel, "replace", True)
        name, args = "batch_server_power", {"actions": ACTIONS}
    else:
        panel.on_confirm = lambda: setattr(panel, "raw", b"new")
        name, args = "update_config_and_restart", WRITE
    async with connect(mode) as client:
        result = await client.call_tool(name, args, raise_on_error=False)
        assert result.is_error and len(panel.prompts) == 1 and not panel.writes


@pytest.mark.parametrize(
    "case", ["ok", "corrupt", "denied", "timeout", "decline", "cancel"]
)
async def test_update(mock_panel, case):
    panel, connect = mock_panel
    panel.corrupt = case == "corrupt"
    if case in {"denied", "timeout"}:
        panel.fail[path(0, "files/write")] = 403 if case == "denied" else "timeout"
    async with connect(
        action=case if case in {"decline", "cancel"} else "accept"
    ) as client:
        result = await client.call_tool(
            "update_config_and_restart",
            {**WRITE, "expected_version": sha256(panel.raw).hexdigest()},
            raise_on_error=False,
        )
        assert len(panel.prompts) == 1
        if case in {"decline", "cancel"}:
            assert result.is_error and not panel.writes
            return
        assert (
            result.data["status"]
            == {
                "ok": "accepted",
                "corrupt": "partial_success",
                "denied": "failed",
                "timeout": "unknown",
            }[case]
        )
        assert panel.writes[0] == (path(0, "files/write"), WRITE["content"].encode())
        assert len(panel.writes) == (2 if case == "ok" else 1)
        if case == "ok":
            assert panel.writes[1] == (path(0, "power"), b'{"signal":"restart"}')
        assert WRITE["content"] not in str(result)


@pytest.mark.parametrize("case", ["reset", "unchanged", "transition", "timeout"])
async def test_wait(mock_panel, case):
    panel, connect = mock_panel
    if case == "reset":
        panel.states.append(("running", 50))
    if case == "transition":
        panel.states.extend([("offline", 0), ("running", None)])
    if case == "timeout":
        panel.fail[path(0, "power")] = "timeout"
    async with connect() as client:
        result = await client.call_tool(
            "restart_and_wait",
            {**ONE, "timeout_seconds": 2 if case == "transition" else 1},
        )
        assert result.data["status"] == (
            "completed" if case in {"transition", "reset"} else "unknown"
        )
        assert len(panel.prompts) == len(panel.writes) == 1
        if case == "timeout":
            assert panel.calls[path(0, "resources")] == 1


@pytest.mark.parametrize(
    "mock_panel",
    [
        {
            "security": {"elicitation_enabled": False},
            "tools": {
                "options": {
                    "client_server_power": {"allowed_signals": ["start", "stop"]}
                }
            },
        }
    ],
    indirect=True,
)
async def test_batch_disabled_signals(mock_panel):
    panel, connect = mock_panel
    async with connect() as client:
        schemas = {t.name: t.input_schema for t in await client.list_tools()}
        assert (
            not {"backup_and_restart", "restart_and_wait", "update_config_and_restart"}
            & schemas.keys()
        )
        schema = schemas["batch_server_power"]["properties"]["actions"]["items"][
            "properties"
        ]["signal"]
        assert (
            set(schema["enum"]) == {"start", "stop"}
            and "kill" not in schema["description"]
        )
        for name, args in [
            ("batch_server_power", {"actions": ACTIONS}),
            ("restart_and_wait", ONE),
            ("update_config_and_restart", WRITE),
        ]:
            assert (await client.call_tool(name, args, raise_on_error=False)).is_error
        assert not panel.calls
        result = await client.call_tool("batch_server_power", {"actions": ACTIONS[1:3]})
        assert (
            not panel.prompts
            and len(panel.writes) == 2
            and result.data["status"] == "accepted"
        )


@pytest.mark.parametrize(
    "mock_panel", [{"capabilities": {"enabled": False}}], indirect=True
)
async def test_mandatory_identity(mock_panel):
    panel, connect = mock_panel
    panel.on_confirm = lambda: setattr(panel, "replace", True)
    async with connect() as client:
        result = await client.call_tool("backup_and_restart", ONE, raise_on_error=False)
        assert result.is_error and len(panel.prompts) == 1 and not panel.writes


@pytest.mark.parametrize(
    "mock_panel", [{"security": {"read_only": True}}], indirect=True
)
async def test_readonly_direct_call(mock_panel):
    panel, connect = mock_panel
    async with connect() as client:
        for name, args in [
            ("batch_server_power", {"actions": ACTIONS}),
            ("update_config_and_restart", WRITE),
            ("restart_and_wait", ONE),
        ]:
            assert (await client.call_tool(name, args, raise_on_error=False)).is_error
    assert not panel.calls and not panel.prompts
