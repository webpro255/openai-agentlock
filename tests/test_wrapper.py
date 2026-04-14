from unittest.mock import AsyncMock

import pytest
from agentlock import AgentLockPermissions, AuthorizationGate, RateLimitConfig
from agents import FunctionTool

from openai_agentlock.identity import Identity
from openai_agentlock.wrapper import wrap_function_tool


def _gate() -> AuthorizationGate:
    return AuthorizationGate()


@pytest.mark.asyncio
async def test_allow_runs_tool(echo_tool, ctx_factory):
    gate = _gate()
    gate.register_tool("echo", AgentLockPermissions(allowed_roles=["reader"]))
    wrapped = wrap_function_tool(gate, echo_tool)

    ident = Identity(user_id="u1", role="reader")
    out = await wrapped.on_invoke_tool(ctx_factory(ident), '{"value": "hi"}')
    assert out == "echo:hi"


@pytest.mark.asyncio
async def test_deny_role_blocks_tool_body(ctx_factory):
    gate = _gate()
    gate.register_tool("blocked", AgentLockPermissions(allowed_roles=["admin"]))

    inner = AsyncMock(return_value="never")
    tool = FunctionTool(
        name="blocked",
        description="",
        params_json_schema={"type": "object", "properties": {}},
        on_invoke_tool=inner,
    )
    wrapped = wrap_function_tool(gate, tool)

    ident = Identity(user_id="u1", role="reader")
    out = await wrapped.on_invoke_tool(ctx_factory(ident), "{}")

    assert "denied" in out
    assert "insufficient_role" in out
    inner.assert_not_called()


@pytest.mark.asyncio
async def test_rate_limit_denies_second_call(counter_tool, ctx_factory):
    gate = _gate()
    gate.register_tool(
        "counter",
        AgentLockPermissions(
            allowed_roles=["reader"],
            rate_limit=RateLimitConfig(max_calls=1, window_seconds=60),
        ),
    )
    wrapped = wrap_function_tool(gate, counter_tool)

    ident = Identity(user_id="u1", role="reader")
    first = await wrapped.on_invoke_tool(ctx_factory(ident), '{"value": "a"}')
    second = await wrapped.on_invoke_tool(ctx_factory(ident), '{"value": "b"}')

    assert first == "n=1:a"
    assert "denied" in second
    assert "rate_limited" in second
    assert len(counter_tool._calls) == 1


@pytest.mark.asyncio
async def test_malformed_json_delegates_to_original(ctx_factory):
    gate = _gate()
    gate.register_tool("t", AgentLockPermissions(allowed_roles=["reader"]))

    inner = AsyncMock(return_value="passthrough")
    tool = FunctionTool(
        name="t",
        description="",
        params_json_schema={"type": "object", "properties": {}},
        on_invoke_tool=inner,
    )
    wrapped = wrap_function_tool(gate, tool)

    out = await wrapped.on_invoke_tool(ctx_factory(Identity("u", "reader")), "not-json{")

    assert out == "passthrough"
    inner.assert_awaited_once()


@pytest.mark.asyncio
async def test_empty_identity_unauthenticated(echo_tool, ctx_factory):
    gate = _gate()
    gate.register_tool("echo", AgentLockPermissions(requires_auth=True))
    wrapped = wrap_function_tool(gate, echo_tool)

    out = await wrapped.on_invoke_tool(ctx_factory(None), '{"value": "hi"}')
    assert "denied" in out
    assert "not_authenticated" in out


@pytest.mark.asyncio
async def test_provenance_recorded_when_session_id_present(echo_tool, ctx_factory):
    gate = _gate()
    gate.register_tool("echo", AgentLockPermissions(allowed_roles=["reader"]))
    wrapped = wrap_function_tool(gate, echo_tool)

    ident = Identity(user_id="u1", role="reader", session_id="s-123")
    await wrapped.on_invoke_tool(ctx_factory(ident), '{"value": "hi"}')

    state = gate._context_tracker.get("s-123")
    assert state is not None
    assert len(state.provenance_log) >= 1
    last = state.provenance_log[-1]
    assert last.tool_name == "echo"
    assert last.writer_id == "echo"
