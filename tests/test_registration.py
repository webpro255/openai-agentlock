import pytest
from agentlock import AgentLockPermissions, AuthorizationGate, ConfigurationError
from agents import Agent, FileSearchTool

from openai_agentlock.identity import Identity
from openai_agentlock.registration import lock_agent, lock_tools


@pytest.mark.asyncio
async def test_lock_tools_wraps_function_tools(echo_tool, ctx_factory):
    gate = AuthorizationGate()
    wrapped = lock_tools(
        gate,
        [echo_tool],
        permissions={"echo": AgentLockPermissions(allowed_roles=["reader"])},
    )
    assert len(wrapped) == 1
    assert wrapped[0] is not echo_tool

    out = await wrapped[0].on_invoke_tool(
        ctx_factory(Identity(user_id="u", role="reader")),
        '{"value": "x"}',
    )
    assert out == "echo:x"


def test_lock_tools_preserves_non_function_tools(echo_tool):
    gate = AuthorizationGate()
    file_search = FileSearchTool(vector_store_ids=["vs_test"])
    result = lock_tools(
        gate,
        [echo_tool, file_search],
        permissions={"echo": AgentLockPermissions(allowed_roles=["r"])},
    )
    assert len(result) == 2
    assert result[1] is file_search


def test_missing_permissions_raises(echo_tool):
    gate = AuthorizationGate()
    with pytest.raises(ConfigurationError):
        lock_tools(gate, [echo_tool])


def test_pre_registered_tool_without_permissions_ok(echo_tool):
    gate = AuthorizationGate()
    gate.register_tool("echo", AgentLockPermissions(allowed_roles=["r"]))
    wrapped = lock_tools(gate, [echo_tool])
    assert len(wrapped) == 1


def test_lock_agent_mutates_tools(echo_tool):
    gate = AuthorizationGate()
    agent = Agent(name="demo", tools=[echo_tool])
    same = lock_agent(
        agent,
        gate,
        permissions={"echo": AgentLockPermissions(allowed_roles=["r"])},
    )
    assert same is agent
    assert agent.tools[0] is not echo_tool
    assert agent.tools[0].name == "echo"
