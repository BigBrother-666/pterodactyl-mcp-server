"""通过 MCP 对照 Application 官方路由，模拟面板不接触真实凭据。"""

import json
from pathlib import Path

import httpx
import pytest
from fastmcp import Client
from fastmcp.client.elicitation import ElicitResult
from fastmcp.client.transports import StreamableHttpTransport
from pydantic import SecretStr

from pterodactyl_mcp.config import Settings
from pterodactyl_mcp.core import binding
from pterodactyl_mcp.server import create_server

ROUTES = json.loads(Path(__file__).with_name("application_routes.json").read_text())
UUID = "1234abcd-1234-4321-a123-123456789abc"
SERVER = {
    "id": 5,
    "uuid": UUID,
    "identifier": "1234abcd",
    "allocation": 7,
    "limits": {"memory": 128, "secret": "hidden"},
    "feature_limits": {"backups": 1},
    "container": {"environment": {"KEY": "hidden"}},
}
NODE = {
    "name": "node",
    "fqdn": "node.test",
    "scheme": "https",
    "location_id": 2,
    "memory": 4096,
    "memory_overallocate": 0,
    "disk": 50000,
    "disk_overallocate": 0,
    "upload_size": 100,
    "daemon_sftp": 2022,
    "daemon_listen": 8080,
}
USER = {
    "email": "a@example.com",
    "username": "alice",
    "first_name": "A",
    "last_name": "B",
}
LOCATION = {"short": "GB", "long": "London"}
LIMITS = {
    "memory": 512,
    "swap": 0,
    "disk": 2048,
    "io": 500,
    "cpu": 100,
    "threads": None,
}
FEATURES = {"databases": 1, "backups": 1, "allocations": 1}
BUILD = {**LIMITS, "allocation": 7, "feature_limits": FEATURES}
DETAILS = {"name": "demo", "user": 3, "external_id": "ext-1", "description": "test"}
STARTUP = {
    "egg": 8,
    "environment": {"VERSION": "latest"},
    "startup": "java -jar server.jar",
    "skip_scripts": False,
}
CONFIGS = {
    "create_node": NODE,
    "update_node": {**NODE, "daemon_base": "/srv/data"},
    "create_location": LOCATION,
    "update_location": LOCATION,
    "create_user": USER,
    "update_user": USER,
    "create_allocations": {"ip": "192.0.2.1", "ports": [25565, 25566]},
    "create_database": {"database": "games", "remote": "%", "host": 4},
    "update_server_build": BUILD,
    "update_server_details": DETAILS,
    "update_server_startup": {**STARTUP, "image": "java:21"},
    "create_server": {
        **DETAILS,
        **STARTUP,
        "limits": LIMITS,
        "feature_limits": FEATURES,
        "docker_image": "java:21",
        "allocation": {"default": 7},
        "start_on_completion": False,
    },
}


def respond(req):
    if req.url.path.endswith("/configuration"):
        return httpx.Response(
            200,
            json={
                "token_id": "hidden",
                "token": "hidden",
                "api": {"port": 8080, "ssl": {"enabled": True, "key": "hidden"}},
            },
        )
    if req.method == "DELETE" or (
        req.method == "POST"
        and (not req.content or req.url.path.endswith("/allocations"))
    ):
        return httpx.Response(204)
    item = {
        "attributes": {
            **SERVER,
            "password": "hidden",
            "relationships": {"password": "hidden"},
            "token": "hidden",
        }
    }
    if "page" in req.url.params:
        return httpx.Response(
            200,
            json={
                "data": [item],
                "meta": {
                    "pagination": {"current_page": 2, "links": {"next": "hidden"}}
                },
            },
        )
    return httpx.Response(200, json=item)


async def test_routes(monkeypatch):
    calls = []

    def mock(req):
        calls.append(req)
        return respond(req)

    monkeypatch.setattr(binding, "key_for", lambda kind: SecretStr(kind))
    app = create_server(
        "https://panel.test",
        Settings(
            security={"allow_sensitive_reads": True, "elicitation_enabled": False}
        ),
        httpx.MockTransport(mock),
    )
    values = {
        "server_id": 5,
        "node_id": 1,
        "location_id": 2,
        "user_id": 3,
        "database_id": 4,
        "nest_id": 6,
        "allocation_id": 7,
        "egg_id": 8,
        "external_id": "ext-1",
        "memory": 512,
        "disk": 1024,
        "location_ids": [2, 9],
        "page": 2,
    }
    async with Client(app) as client:
        schemas = {
            t.name: t.input_schema
            for t in await client.list_tools()
            if t.name.startswith("application_")
        }
        assert set(schemas) == set(ROUTES)
        for name, route in ROUTES.items():
            calls.clear()
            args = {k: values[k] for k in schemas[name]["properties"] if k in values}
            config = CONFIGS.get(name.removeprefix("application_"))
            if config:
                args["config"] = config
            result = await client.call_tool(name, args, raise_on_error=False)
            assert not result.is_error, (name, result)
            assert "hidden" not in str(result)
            req = calls[-1]
            assert all(
                r.headers["authorization"] == "Bearer application" for r in calls
            )
            expected = route.format(
                node=1,
                location=2,
                user=3,
                database=4,
                id=5,
                nest=6,
                allocation=7,
                egg=8,
                external_id="ext-1",
            )
            assert f"{req.method} {req.url.path}" == expected, name
            assert len(calls) == (2 if name == "application_update_server_build" else 1)
            if config:
                expected_body = config
                if name == "application_create_allocations":
                    expected_body = {**config, "ports": ["25565", "25566"]}
                assert json.loads(req.content) == expected_body, name
            elif req.method != "GET":
                assert result.data == {"status": "accepted"}
            elif name == "application_get_node_configuration":
                assert result.data["api_port"] == 8080
            elif "page" in args:
                assert result.data["pagination"] == {"current_page": 2}
                assert req.url.params["page"] == "2"
                assert "include" not in req.url.params
                if "location_ids" in args:
                    assert req.url.params.get_list("location_ids[]") == ["2", "9"]
                    assert (
                        req.url.params["memory"] == "512"
                        and req.url.params["disk"] == "1024"
                    )
            else:
                assert result.data["id"] == 5


@pytest.fixture
async def admin_panel(serve_mcp):
    calls = []
    prompts = []

    def mock(req):
        calls.append((req.method, req.url.path, req.headers["authorization"]))
        if req.headers["authorization"] == "Bearer denied":
            return httpx.Response(403, json={"message": "hidden"})
        if req.url.path.startswith("/api/client/"):
            attrs = SERVER.copy()
            if req.headers["authorization"] == "Bearer mismatch":
                attrs["uuid"] = UUID[:-1] + "d"
            return httpx.Response(200, json={"attributes": attrs})
        if req.headers["authorization"] == "Bearer changed" and len(calls) > 1:
            return httpx.Response(200, json={"attributes": {**SERVER, "allocation": 8}})
        return respond(req)

    app = create_server(
        "https://panel.test", Settings(), httpx.MockTransport(mock)
    ).http_app()
    async with serve_mcp(app) as url:

        def connect(client=None, admin=None, target=None, mode="legacy"):
            async def handler(message, response_type, params, context):
                prompts.append(message)
                if target is None:
                    return ElicitResult(action="decline")
                return ElicitResult(
                    action="accept", content={"approved": True, "target": target}
                )

            headers = {}
            if client:
                headers["X-Pterodactyl-Client-Key"] = client
            if admin:
                headers["X-Pterodactyl-Application-Key"] = admin
            return Client(
                StreamableHttpTransport(url, headers=headers),
                elicitation_handler=handler,
                mode=mode,
            )

        yield connect, calls, prompts


async def test_mapping(admin_panel):
    connect, calls, prompts = admin_panel
    for key, admin in [
        (None, None),
        ("client", None),
        (None, "admin"),
        ("client", "admin"),
        ("mismatch", "admin"),
        ("client", "denied"),
    ]:
        calls.clear()
        async with connect(key, admin) as client:
            name = "map_server_identifier"
            assert (name in {t.name for t in await client.list_tools()}) == bool(
                key and admin
            )
            result = await client.call_tool(
                name, {"server_id": 5}, raise_on_error=False
            )
            assert "hidden" not in str(result)
            if not key or not admin:
                assert result.is_error and not calls
                continue
            assert calls[0] == ("GET", "/api/application/servers/5", "Bearer " + admin)
            if admin == "denied":
                assert result.is_error and len(calls) == 1
                continue
            assert calls[1:] == [
                ("GET", "/api/client/servers/1234abcd", "Bearer " + key)
            ]
            if key == "mismatch":
                assert result.is_error
            else:
                assert result.data == {
                    "server_id": 5,
                    "server_identifier": "1234abcd",
                    "uuid": UUID,
                }
    assert not prompts


@pytest.mark.parametrize("mode", ["legacy", "2026-07-28"])
async def test_strong_confirmation(admin_panel, mode):
    connect, calls, prompts = admin_panel
    for target in (None, "4", "5"):
        async with connect(admin="admin", target=target, mode=mode) as client:
            result = await client.call_tool(
                "application_force_delete_server",
                {"server_id": 5},
                raise_on_error=False,
            )
            assert result.is_error == (target != "5")
            assert len(calls) == int(target == "5")
    assert len(prompts) == 3 and "强制" in prompts[0]
    assert calls == [("DELETE", "/api/application/servers/5/force", "Bearer admin")]


async def test_changed_build(admin_panel):
    connect, calls, prompts = admin_panel
    async with connect(admin="changed", target="5") as client:
        result = await client.call_tool(
            "application_update_server_build",
            {"server_id": 5, "config": BUILD},
            raise_on_error=False,
        )
        assert result.is_error
    assert len(prompts) == 1 and all(x in prompts[0] for x in ("128", "512", "MB", "%"))
    assert [method for method, _, _ in calls] == ["GET", "GET"]


async def test_invalid_and_sensitive(admin_panel):
    connect, calls, prompts = admin_panel
    async with connect(admin="admin") as client:
        for name, args in [
            ("get_node_configuration", {"node_id": 1}),
            ("list_users", {}),
            ("get_server_by_external_id", {"external_id": "../5"}),
            ("get_server", {"server_id": 0}),
            ("create_user", {"config": {**USER, "password": "invalid"}}),
            ("create_user", {"config": {**USER, "root_admin": True}}),
            (
                "create_allocations",
                {"node_id": 1, "config": {"ip": "192.0.2.1", "ports": [65536]}},
            ),
            ("delete_server", {"server_id": 5, "force": True}),
        ]:
            assert (
                await client.call_tool(
                    "application_" + name, args, raise_on_error=False
                )
            ).is_error, name
    assert not calls and not prompts


async def test_startup_confirmation(admin_panel):
    connect, calls, prompts = admin_panel
    config = CONFIGS["update_server_startup"]
    async with connect(admin="admin") as client:
        for params in (
            {"startup": "run --token=hidden"},
            {"environment": {"API_KEY": "hidden"}},
            {},
        ):
            result = await client.call_tool(
                "application_update_server_startup",
                {"server_id": 5, "config": {**config, **params}},
                raise_on_error=False,
            )
            assert result.is_error and "hidden" not in str(result)
    assert not calls
    assert len(prompts) == 1 and config["startup"] in prompts[0]
    assert "VERSION" in prompts[0] and "latest" not in prompts[0]
