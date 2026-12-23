"""通过真实的 MCP HTTP 客户端验证本地面板。仅显式指定 --live-panel 后读取凭据。"""

import re
from pathlib import Path
from uuid import UUID

import httpx
import pytest
from dotenv import dotenv_values
from fastmcp import Client
from fastmcp.client.elicitation import ElicitResult
from fastmcp.client.transports import StreamableHttpTransport
from pydantic import SecretStr

from pterodactyl_mcp.config import Settings
from pterodactyl_mcp.server import create_server

pytestmark = pytest.mark.live


@pytest.fixture(scope="session")
def live_config(pytestconfig):
    url = pytestconfig.getoption("--live-panel")
    if not url:
        pytest.skip("未指定 --live-panel，跳过真实面板联调")
    base = httpx.URL(url)
    if (
        base.scheme not in {"http", "https"}
        or not base.host
        or base.userinfo
        or base.query
        or base.fragment
        or base.path != "/"
    ):
        pytest.fail("请指定不含凭据、路径和查询参数的可信面板根地址", pytrace=False)
    env = dotenv_values(Path(__file__).with_name(".env"), interpolate=False)
    keys = {}
    for role in ("Client", "Application"):
        name = f"PTERODACTYL_{role.upper()}_KEY"
        value = (env.get(name) or "").strip()
        if not value or not value.isascii() or not value.isprintable():
            pytest.fail(f"tests/.env 缺少有效的 {name}", pytrace=False)
        keys[role] = SecretStr(value)
    return base.copy_with(path="/"), keys


@pytest.fixture
async def live(live_config, serve_mcp, request, panel_transport):
    base, keys = live_config
    transport = panel_transport(base)
    # 只有拒绝征询用例会注册变更工具，传输层仍只允许 GET。
    decline = getattr(request, "param", False)
    settings = Settings.model_validate({"security": {"read_only": not decline}})
    app = create_server(str(base), settings, transport).http_app()
    async with serve_mcp(app) as url:

        def connect(*roles, mode="auto"):
            async def reject(message, response_type, params, context):
                connect.prompts += 1
                return ElicitResult(action="decline")

            headers = {
                f"X-Pterodactyl-{role}-Key": keys[role].get_secret_value()
                for role in roles
            }
            return Client(
                StreamableHttpTransport(url, headers=headers),
                mode=mode,
                elicitation_handler=reject,
                timeout=25,
            )

        connect.prompts = 0
        connect.transport = transport
        yield connect
        assert transport.blocked == 0


async def call(client, tool, **params):
    result = await client.call_tool(tool, params, raise_on_error=False)
    if result.is_error:
        # 不打印原始结果、面板内容或请求头。
        code = (
            re.search(r"HTTP [0-9]{3}", result.content[0].text)
            if result.content
            else None
        )
        pytest.fail(
            f"{tool} 调用失败 {code.group() if code else '请检查面板可用性与权限'}",
            pytrace=False,
        )
    if not isinstance(result.data, dict):
        pytest.fail(f"{tool} 未返回结构化对象", pytrace=False)
    return result.data


async def first_server(client):
    page = await call(client, "client_list_servers")
    if not page["servers"]:
        pytest.skip("当前 Client 用户没有可访问的服务器")
    return page["servers"][0]


@pytest.mark.parametrize(
    "roles", [(), ("Client",), ("Application",), ("Client", "Application")]
)
async def test_discovery_and_key_routing(live, roles):
    async with live(*roles) as client:
        names = {t.name for t in await client.list_tools()}
        assert not names.intersection(
            {
                "client_server_power",
                "client_write_file",
                "client_read_file",
                "client_upload_file",
            }
        )
        if not roles:
            assert not names
        for role in ("Client", "Application"):
            tool = role.lower() + "_list_servers"
            assert (tool in names) == (role in roles)
            if role in roles:
                data = await call(client, tool, page=1)
                assert isinstance(data["servers"], list)
                assert data["pagination"]["current_page"] == 1
                for server in data["servers"]:
                    UUID(server["uuid"])
                    if role == "Application":
                        assert isinstance(server["id"], int)
                    else:
                        assert len(server["identifier"]) == 8
            else:
                before = len(live.transport.responses)
                result = await client.call_tool(tool, {}, raise_on_error=False)
                assert result.is_error
                assert len(live.transport.responses) == before


async def test_same_server(live):
    async with live("Client", "Application") as client:
        first = await first_server(client)
        page = await call(client, "application_list_servers")
        by_uuid = {row["uuid"]: row for row in page["servers"]}
        if first["uuid"] not in by_uuid and page["pagination"]["total_pages"] > 1:
            pytest.skip("两侧首屏未包含同一服务器")
        assert first["uuid"] in by_uuid
        assert by_uuid[first["uuid"]]["identifier"] == first["identifier"]
        for tool in ("client_get_server", "get_server_capabilities"):
            detail = await call(client, tool, server_identifier=first["identifier"])
            assert detail["uuid"] == first["uuid"]
            assert isinstance(detail["feature_limits"], dict)


@pytest.mark.parametrize(
    ("tool", "field", "kind"),
    [
        ("client_get_resources", "current_state", str),
        ("get_server_overview", "resources", dict),
        ("client_list_files", "files", list),
        ("client_list_allocations", "data", list),
        ("client_list_databases", "data", list),
        ("client_list_backups", "data", list),
        ("client_list_variables", "data", list),
        ("client_list_schedules", "data", list),
        ("client_server_activity", "data", list),
    ],
)
async def test_server_queries(live, tool, field, kind):
    async with live("Client") as client:
        first = await first_server(client)
        data = await call(client, tool, server_identifier=first["identifier"])
        assert isinstance(data[field], kind)
        if tool == "get_server_overview":
            assert data["server"]["uuid"] == first["uuid"]
        if tool in {"client_list_variables", "client_list_databases"}:
            assert all(
                not {
                    "password",
                    "server_value",
                    "default_value",
                    "relationships",
                }.intersection(item)
                for item in data[field]
            )


async def test_account(live):
    async with live("Client") as client:
        account = await call(client, "client_get_account")
        assert isinstance(account["id"], int)
        assert "email" not in account
        assert isinstance((await call(client, "client_account_activity"))["data"], list)
        assert isinstance(
            (await call(client, "client_show_permissions"))["attributes"][
                "permissions"
            ],
            dict,
        )


@pytest.mark.parametrize("live", [True], indirect=True)
@pytest.mark.parametrize("mode", ["legacy", "2026-07-28"])
async def test_decline_after_real_preflight(live, mode):
    async with live("Client", mode=mode) as client:
        first = await first_server(client)
        before = len(live.transport.responses)
        result = await client.call_tool(
            "client_server_power",
            {"server_identifier": first["identifier"], "signal": "restart"},
            raise_on_error=False,
        )
        assert result.is_error
        assert live.prompts == 1
        assert len(live.transport.responses) > before
        assert all(status == 200 for status in live.transport.responses[before:])


async def test_wings_handshake(live, live_config, pytestconfig):
    """只握手并关闭，禁止在 WS 连接上传递令牌。WSS 额外验证认证。"""
    import asyncio
    import json

    from websockets.exceptions import WebSocketException

    from pterodactyl_mcp.api.client.console import NodeConnection

    opt = pytestconfig.getoption("--live-wings")
    if not opt:
        pytest.skip("未指定 --live-wings")
    endpoint = httpx.URL(opt)
    if (
        endpoint.scheme not in {"ws", "wss"}
        or not endpoint.host
        or endpoint.userinfo
        or endpoint.query
        or endpoint.fragment
        or endpoint.path != "/"
    ):
        pytest.fail("需要可信的 Wings 根地址", pytrace=False)
    base, keys = live_config
    async with live("Client") as client:
        server = await first_server(client)
    identifier = server["identifier"]
    if not re.fullmatch("[a-zA-Z0-9]{8}", identifier):
        pytest.fail("面板短标识无效", pytrace=False)
    # 仅显式指定双地址后访问此单一端点，不扩大普通联调的传输白名单。
    try:
        async with httpx.AsyncClient(
            base_url=base, trust_env=False, follow_redirects=False, timeout=8
        ) as http:
            result = await http.get(
                f"/api/client/servers/{identifier}/websocket",
                headers={
                    "Authorization": "Bearer " + keys["Client"].get_secret_value(),
                    "Accept": "application/json",
                },
            )
            data = result.raise_for_status().json()["data"]
        url = endpoint.copy_with(path=f"/api/servers/{UUID(server['uuid'])}/ws")
        if httpx.URL(data["socket"]) != url:
            pytest.fail("面板返回的节点与显式指定的节点或服务器不符", pytrace=False)
        async with (
            asyncio.timeout(10),
            NodeConnection(
                str(url),
                origin=str(base).rstrip("/"),
                proxy=None,
                open_timeout=5,
                close_timeout=1,
            ) as ws,
        ):
            if ws.remote_address is None or ws.response.status_code != 101:
                pytest.fail("Wings 握手失败", pytrace=False)
            if endpoint.scheme == "wss":
                if ws.request.path != url.path:
                    pytest.fail("Wings 连接路径不符", pytrace=False)
                await ws.send(json.dumps({"event": "auth", "args": [data["token"]]}))
                if json.loads(await ws.recv()).get("event") != "auth success":
                    pytest.fail("Wings 认证失败", pytrace=False)
        if ws.close_code is None:
            pytest.fail("Wings 连接未关闭", pytrace=False)
    except (
        KeyError,
        ValueError,
        TypeError,
        OSError,
        httpx.HTTPError,
        WebSocketException,
    ) as exc:
        pytest.fail(f"Wings 联调异常 {type(exc).__name__}", pytrace=False)
