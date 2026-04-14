"""Shared fixtures.

Provides a minimal context object for directly invoking wrapped
``FunctionTool.on_invoke_tool`` without standing up a full agent run.
"""

from __future__ import annotations

from typing import Any

import pytest
from agents import function_tool
from agents.tool_context import ToolContext
from agents.usage import Usage


def make_ctx(inner: Any = None, tool_name: str = "tool") -> ToolContext:
    return ToolContext(
        context=inner,
        usage=Usage(),
        tool_name=tool_name,
        tool_call_id="call-test",
        tool_arguments="{}",
    )


@pytest.fixture
def ctx_factory():
    return make_ctx


@pytest.fixture
def echo_tool():
    @function_tool
    def echo(value: str) -> str:
        return f"echo:{value}"

    return echo


@pytest.fixture
def counter_tool():
    calls: list[int] = []

    @function_tool
    def counter(value: str) -> str:
        calls.append(1)
        return f"n={len(calls)}:{value}"

    counter._calls = calls  # type: ignore[attr-defined]
    return counter
