from types import SimpleNamespace

import pytest
from fastmcp.exceptions import ToolError
from mcp import types
from pydantic import SecretStr

from pterodactyl_mcp.core.confirmation import Confirmations, check_approval
from pterodactyl_mcp.core.observability import Call, current_call


@pytest.mark.parametrize(
    "change", ["identity", "params", "expired", "unchecked", "reuse"]
)
async def test_approval_binding(change):
    flow = Confirmations()
    ctx = SimpleNamespace(
        request_context=SimpleNamespace(protocol_version="2026-07-28"),
        input_responses=None,
        request_state=None,
    )

    async def ask(identity="alice", signal="stop"):
        return await flow.ask(
            ctx, "停机", None, "power", {"signal": signal}, SecretStr(identity)
        )

    prompt = await ask()
    ctx.request_state = prompt.request_state
    ctx.input_responses = {
        "approval": types.ElicitResult(
            action="accept", content={"approved": change != "unchecked"}
        )
    }
    if change == "expired":
        flow.pending[ctx.request_state] = (0, flow.pending[ctx.request_state][1])
    if change == "reuse":
        assert await ask() is None
    with pytest.raises(ToolError):
        await ask(
            "bob" if change == "identity" else "alice",
            "kill" if change == "params" else "stop",
        )
    assert not flow.pending


@pytest.mark.parametrize("change", ["target", "action", "order"])
async def test_batch_approval_binds_each_action(change):
    from pydantic import TypeAdapter

    from pterodactyl_mcp.models.composite import power_actions

    validate = TypeAdapter(power_actions(["start", "stop"])).validate_python
    actions = [
        {"server_identifier": "00000001", "signal": "start"},
        {"server_identifier": "00000002", "signal": "stop"},
    ]
    flow = Confirmations()
    ctx = SimpleNamespace(
        request_context=SimpleNamespace(protocol_version="2026-07-28"),
        input_responses=None,
        request_state=None,
    )

    async def ask():
        return await flow.ask(
            ctx,
            "批量操作",
            None,
            "batch_server_power",
            {"actions": validate(actions)},
            SecretStr("alice"),
        )

    ctx.request_state = (await ask()).request_state
    ctx.input_responses = {
        "approval": types.ElicitResult(action="accept", content={"approved": True})
    }
    if change == "target":
        actions[0]["server_identifier"] = "00000003"
    elif change == "action":
        actions[0]["signal"] = "stop"
    else:
        actions.reverse()
    with pytest.raises(ToolError, match="操作发生变化"):
        await ask()
    assert not flow.pending


@pytest.mark.parametrize("explicit", [False, True])
@pytest.mark.parametrize(
    "case",
    ["accept", "decline", "cancel", "timeout", "unsupported", "exception", "invalid"],
)
async def test_confirmation_write_guard(explicit, case, monkeypatch):
    """模拟传统协议的征询边界，检查所有拒绝路径均停在面板写请求之前。"""
    import httpx

    from pterodactyl_mcp.config import Settings
    from pterodactyl_mcp.core import binding
    from pterodactyl_mcp.registry import Registry
    from pterodactyl_mcp.registry.modules import register

    async def elicit(**kwargs):
        if case == "timeout":
            raise TimeoutError
        if case == "unsupported":
            raise NotImplementedError
        if case == "exception":
            raise RuntimeError
        return types.ElicitResult(
            action="accept" if case == "invalid" else case,
            content={"approved": "true" if case == "invalid" else True},
        )

    ctx = SimpleNamespace(
        session=SimpleNamespace(elicit_form=elicit),
        request_id=1,
        input_responses=None,
        request_context=SimpleNamespace(protocol_version="2025-11-25"),
    )
    calls = []

    def mock(req):
        calls.append(req.method)
        return httpx.Response(204)

    settings = Settings(security={"elicitation_enabled": True} if explicit else {})
    registry = Registry(settings)
    register(registry)
    registry.select()
    monkeypatch.setattr(binding, "key_for", lambda _: SecretStr("test"))
    published = []
    mcp = SimpleNamespace(tool=lambda **_: published.append)
    async with httpx.AsyncClient(
        base_url="https://panel.test", transport=httpx.MockTransport(mock)
    ) as http:
        binding.publish_tool(
            mcp,
            registry.functions["application_suspend_server"],
            http,
            settings,
            Confirmations(),
        )
        if case == "accept":
            await published[0](ctx, server_id=5)
            assert calls == ["POST"]
        else:
            with pytest.raises(ToolError):
                await published[0](ctx, server_id=5)
            assert calls == []


@pytest.mark.parametrize(
    ("content", "approved"),
    [
        ({}, None),
        ({"approved": "private-value"}, None),
        ({"approved": False}, False),
        ({"approved": True, "target": "wrong"}, True),
    ],
)
def test_denied_approval_metadata(content, approved):
    call = Call()
    token = current_call.set(call)
    try:
        with pytest.raises(ToolError, match="未获得明确授权"):
            check_approval(
                types.ElicitResult(action="accept", content=content), "expected"
            )
    finally:
        current_call.reset(token)
    assert call.confirmation == {
        "confirmation_action": "accept",
        "approved_present": "approved" in content,
        "approved": approved,
    }
