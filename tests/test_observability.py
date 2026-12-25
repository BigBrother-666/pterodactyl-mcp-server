import asyncio
import json

import httpx
import pytest
from fastmcp import Client
from fastmcp.client.elicitation import ElicitResult
from fastmcp.client.transports import StreamableHttpTransport
from prometheus_client.parser import text_string_to_metric_families
from pydantic import SecretStr
from starlette.testclient import TestClient

from pterodactyl_mcp.config import Settings
from pterodactyl_mcp.core import binding
from pterodactyl_mcp.core.observability import current_call
from pterodactyl_mcp.server import create_server


async def test_tool_monitoring(serve_mcp, unused_tcp_port_factory, caplog):
    metrics_port = unused_tcp_port_factory()
    caplog.set_level("INFO", logger="pterodactyl_mcp.core.observability")
    secret = "private-test-value"
    write_calls = []

    def panel(req):
        if req.url.path == "/api/client":
            raise httpx.ReadTimeout(secret)
        if req.url.path.endswith("/power"):
            write_calls.append(req.url.path)
            return httpx.Response(403 if "00000002" in req.url.path else 204)
        identifier = req.url.path.rsplit("/", 1)[-1]
        return httpx.Response(
            200,
            json={
                "attributes": {
                    "uuid": f"{identifier}-1234-1234-1234-123456789abc",
                    "name": secret,
                }
            },
        )

    schemas = []

    async def elicit(message, response_type, params, context):
        schemas.append(params.requested_schema)
        return ElicitResult(action="accept", content={"approved": True})

    async def decline(message, response_type, params, context):
        schemas.append(params.requested_schema)
        return ElicitResult(action="decline")

    settings = Settings(
        observability={
            "enabled": True,
            "metrics_port": metrics_port,
            "log_all_calls": True,
            "log_call_details": True,
        },
        capabilities={"enabled": False},
        tools={"client": {"backups": False}},
    )
    app = create_server(
        "https://panel.test", settings, httpx.MockTransport(panel)
    ).http_app()
    power = {"server_identifier": "00000001", "signal": "restart"}
    async with serve_mcp(app) as url, httpx.AsyncClient(trust_env=False) as http:
        metrics_url = f"http://127.0.0.1:{metrics_port}/metrics"
        assert (
            await http.get(url.removesuffix("/mcp") + "/metrics")
        ).status_code == 404
        async with Client(StreamableHttpTransport(url), mode="legacy") as client:
            assert await client.list_tools() == []
            assert (
                await client.call_tool("client_list_servers", {}, raise_on_error=False)
            ).is_error
        headers = {"X-Pterodactyl-Client-Key": secret}
        transport = StreamableHttpTransport(url, headers=headers)
        async with Client(
            transport, mode="2026-07-28", elicitation_handler=elicit
        ) as client:
            for name, args in [
                (secret, {}),
                ("client_create_backup", {}),
                ("client_list_servers", {"page": secret}),
                ("client_list_servers", {}),
            ]:
                assert (
                    await client.call_tool(name, args, raise_on_error=False)
                ).is_error
            await client.call_tool("client_server_power", power)
            result = await client.call_tool(
                "batch_server_power",
                {"actions": [power, power | {"server_identifier": "00000002"}]},
            )
            assert result.data["status"] == "partial_success"
        async with Client(
            StreamableHttpTransport(url, headers=headers),
            mode="legacy",
            elicitation_handler=decline,
        ) as client:
            result = await client.call_tool(
                "client_server_power", power, raise_on_error=False
            )
            assert result.is_error
        response = await http.get(metrics_url)
        response.raise_for_status()
        assert secret not in response.text
        samples = {
            (s.name, tuple(sorted(s.labels.items()))): s.value
            for family in text_string_to_metric_families(response.text)
            for s in family.samples
        }

        def metric(suffix, **labels):
            return samples.get(
                (f"pterodactyl_mcp_tool_{suffix}", tuple(sorted(labels.items()))), 0
            )

        for tool, outcome, count in [
            ("client_list_servers", "missing_key", 1),
            ("_unavailable", "unavailable", 2),
            ("client_list_servers", "invalid_arguments", 1),
            ("client_list_servers", "timeout", 1),
            ("client_server_power", "awaiting_confirmation", 1),
            ("client_server_power", "accepted", 1),
            ("client_server_power", "confirmation_denied", 1),
            ("batch_server_power", "awaiting_confirmation", 1),
            ("batch_server_power", "partial_success", 1),
        ]:
            assert metric("calls_total", tool=tool, outcome=outcome) == count, (
                tool,
                outcome,
                samples,
            )
        assert metric("executions_total", tool="client_server_power") == 1
        assert metric("executions_total", tool="batch_server_power") == 1
        assert (
            metric("execution_duration_seconds_count", tool="client_server_power") == 1
        )
        assert len(write_calls) == 3
        events = [
            json.loads(record.getMessage())
            for record in caplog.records
            if record.name == "pterodactyl_mcp.core.observability"
        ]
        assert len(schemas) == 3
        for schema in schemas:
            assert "title" not in schema
            assert "approved" in schema["required"]
            assert "default" not in schema["properties"]["approved"]
        denied = next(e for e in events if e["outcome"] == "confirmation_denied")
        assert denied["tool_module"] == "client.power"
        assert denied["tool_api"] == "client"
        assert denied["tool_risk"] == "disruptive"
        assert denied["arguments"] == power
        assert "result" not in denied
        partial = next(e for e in events if e["outcome"] == "partial_success")
        assert partial["arguments"] == {"action_count": 2}
        assert partial["result"] == {"status": "partial_success", "step_count": 2}
        for event in events:
            if event["outcome"] in {"missing_key", "unavailable", "invalid_arguments"}:
                assert "arguments" not in event and "result" not in event
        assert denied["confirmation_action"] == "decline"
        assert denied["approved_present"] is False
        assert denied["approved"] is None
        assert any(e.get("approved") is True for e in events)
        assert len(events) == 10
        assert len({event["call_id"] for event in events}) == 10
        assert secret not in json.dumps(events)
        assert any(
            event["stage"] == "execution" and event["error_category"] == "timeout"
            for event in events
        )
    async with httpx.AsyncClient(trust_env=False) as http:
        with pytest.raises(httpx.ConnectError):
            await http.get(metrics_url)


@pytest.mark.parametrize("details", [False, True])
async def test_file_call_details(details, caplog, monkeypatch):
    primary, secondary = "client-test-key", "application-test-key"
    monkeypatch.setattr(
        binding,
        "key_for",
        lambda kind: SecretStr(primary if kind == "client" else secondary),
    )
    caplog.set_level("INFO", logger="pterodactyl_mcp.core.observability")
    panel = httpx.MockTransport(
        lambda _: httpx.Response(
            200, json={"data": [{"attributes": {"name": "private-filename"}}]}
        )
    )
    settings = Settings(
        observability={
            "enabled": True,
            "log_all_calls": True,
            "log_call_details": details,
        },
    )
    mcp = create_server("https://panel.test", settings, panel)

    await mcp.call_tool(
        "client_list_files", {"server_identifier": "00000001", "root": f"/{secondary}"}
    )
    event = json.loads(caplog.records[-1].getMessage())
    if details:
        assert event["arguments"] == {
            "server_identifier": "00000001",
            "root": "[已脱敏]",
        }
        assert event["result"] == {"status": "success", "entry_count": 1}
    else:
        assert "arguments" not in event and "result" not in event
    assert all(
        value not in caplog.text for value in (primary, secondary, "private-filename")
    )


def test_monitoring_disabled():
    app = create_server("https://panel.test", Settings()).http_app()
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/metrics").status_code == 404


async def test_monitoring_cancelled(caplog, monkeypatch):
    started = asyncio.Event()

    async def panel(req):
        started.set()
        await asyncio.Future()

    monkeypatch.setattr(binding, "key_for", lambda _: SecretStr("test"))
    settings = Settings(observability={"enabled": True})
    mcp = create_server("https://panel.test", settings, httpx.MockTransport(panel))

    async def call():
        try:
            await mcp.call_tool("client_list_servers")
        finally:
            assert current_call.get() is None

    task = asyncio.create_task(call())
    try:
        await asyncio.wait_for(started.wait(), timeout=3)
    finally:
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    event = json.loads(caplog.records[-1].getMessage())
    assert event["outcome"] == "cancelled"
    assert event["stage"] == "execution"
    assert event["execution_ms"] is not None
