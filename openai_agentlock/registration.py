"""Register and wrap tools in bulk."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from agentlock import AgentLockPermissions, AuthorizationGate, ConfigurationError
from agents import FunctionTool

from openai_agentlock.denial import DenialFormatter
from openai_agentlock.identity import IdentityResolver
from openai_agentlock.wrapper import wrap_function_tool

PermissionsMap = Mapping[str, AgentLockPermissions | dict[str, Any]]


def _is_registered(gate: AuthorizationGate, name: str) -> bool:
    registry = getattr(gate, "registered_tools", None)
    if isinstance(registry, Mapping):
        return name in registry
    internal = getattr(gate, "_tools", None)
    if isinstance(internal, Mapping):
        return name in internal
    return False


def lock_tools(
    gate: AuthorizationGate,
    tools: list,
    *,
    permissions: PermissionsMap | None = None,
    identity: IdentityResolver | None = None,
    formatter: DenialFormatter | None = None,
) -> list:
    """Wrap every ``FunctionTool`` in ``tools`` with ``gate``.

    If ``permissions`` is supplied, each ``FunctionTool`` name must either
    already be registered on the gate or have an entry in the mapping.
    Missing entries raise ``ConfigurationError`` (deny by default).

    Non-``FunctionTool`` entries (hosted tools, MCP servers, computer-use,
    etc.) are returned unchanged; AgentLock cannot intercept them here.
    """

    perms = permissions or {}
    out: list = []
    for tool in tools:
        if not isinstance(tool, FunctionTool):
            out.append(tool)
            continue

        if tool.name in perms:
            gate.register_tool(tool.name, perms[tool.name])
        elif not _is_registered(gate, tool.name):
            raise ConfigurationError(
                f"Tool '{tool.name}' has no AgentLock permissions. "
                "Register it on the gate or pass permissions=...; "
                "tools without permissions are denied by default."
            )

        out.append(
            wrap_function_tool(gate, tool, identity=identity, formatter=formatter)
        )
    return out


def lock_agent(
    agent: Any,
    gate: AuthorizationGate,
    *,
    permissions: PermissionsMap | None = None,
    identity: IdentityResolver | None = None,
    formatter: DenialFormatter | None = None,
) -> Any:
    """Wrap ``agent.tools`` in place. Returns the same ``agent``."""

    agent.tools = lock_tools(
        gate,
        list(agent.tools),
        permissions=permissions,
        identity=identity,
        formatter=formatter,
    )
    return agent
