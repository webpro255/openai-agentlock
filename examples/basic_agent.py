"""Minimal example: role-based denial on a single locked tool.

Run directly with: ``python examples/basic_agent.py``. No OpenAI API key
needed; this exercises the wrapped tool by invoking its ``on_invoke_tool``
directly, the way the Agents SDK runner would.
"""

from __future__ import annotations

import asyncio

from agentlock import AgentLockPermissions, AuthorizationGate
from agents import Agent, function_tool
from agents.tool_context import ToolContext
from agents.usage import Usage

from openai_agentlock import Identity, lock_agent


@function_tool
def read_record(record_id: str) -> str:
    return f"record:{record_id}"


def _ctx(identity: Identity, tool_name: str) -> ToolContext:
    return ToolContext(
        context=identity,
        usage=Usage(),
        tool_name=tool_name,
        tool_call_id="example",
        tool_arguments="{}",
    )


async def main() -> None:
    gate = AuthorizationGate()
    agent = Agent(name="demo", tools=[read_record])
    lock_agent(
        agent,
        gate,
        permissions={
            "read_record": AgentLockPermissions(
                allowed_roles=["reader", "admin"],
                requires_auth=True,
            ),
        },
    )

    tool = agent.tools[0]

    allowed = await tool.on_invoke_tool(
        _ctx(Identity(user_id="alice", role="reader"), tool.name),
        '{"record_id": "42"}',
    )
    print("reader:", allowed)

    denied = await tool.on_invoke_tool(
        _ctx(Identity(user_id="mallory", role="guest"), tool.name),
        '{"record_id": "42"}',
    )
    print("guest: ", denied)


if __name__ == "__main__":
    asyncio.run(main())
