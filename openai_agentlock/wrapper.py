"""Wrap an OpenAI Agents SDK ``FunctionTool`` with an AgentLock gate.

The wrapper replaces ``FunctionTool.on_invoke_tool`` with an async
authorization layer:

1. Parse the argument JSON string; on parse failure defer to the original
   handler (the SDK already renders schema errors).
2. Resolve caller identity from ``ToolContext.context``.
3. Call ``gate.authorize``.
4. On deny / defer / step-up, return a formatted string so the model can
   read the outcome.
5. On allow, invoke the original handler, consume the token, apply any
   ``modify_output_fn`` transform, and record tool output provenance.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
from typing import Any

from agentlock import AuthorizationGate, ContextSource, DecisionType
from agents import FunctionTool

from openai_agentlock.denial import DenialFormatter, default_denial_formatter
from openai_agentlock.identity import IdentityResolver, default_identity_resolver


def wrap_function_tool(
    gate: AuthorizationGate,
    tool: FunctionTool,
    *,
    identity: IdentityResolver | None = None,
    formatter: DenialFormatter | None = None,
) -> FunctionTool:
    """Return a new ``FunctionTool`` that routes calls through ``gate``.

    The caller is expected to have already registered permissions for
    ``tool.name`` on ``gate``. ``registration.lock_tools`` enforces this.
    """

    resolve_identity = identity or default_identity_resolver
    format_denial = formatter or default_denial_formatter
    original = tool.on_invoke_tool
    tool_name = tool.name

    async def authorizing_invoke(ctx: Any, arguments: str) -> Any:
        try:
            parsed = json.loads(arguments) if arguments else {}
            if not isinstance(parsed, dict):
                parsed = {}
        except json.JSONDecodeError:
            return await original(ctx, arguments)

        ident = resolve_identity(ctx)

        metadata: dict[str, Any] = dict(ident.metadata)
        if ident.session_id:
            metadata.setdefault("session_id", ident.session_id)

        result = gate.authorize(
            tool_name,
            user_id=ident.user_id,
            role=ident.role,
            parameters=parsed,
            metadata=metadata or None,
        )

        if result.decision != DecisionType.ALLOW and result.decision != DecisionType.MODIFY:
            return format_denial(tool_name, result)

        output = await original(ctx, arguments)

        token = result.token
        if token is not None:
            try:
                token.consume()
            except Exception:
                # Replay / expiry on the happy path should not happen; if it
                # does, surface it as a denial-shaped string so the run keeps
                # flowing.
                return format_denial(tool_name, result)

        if result.modify_output_fn is not None:
            output = result.modify_output_fn(str(output))

        if ident.session_id:
            content_hash = hashlib.sha256(str(output).encode("utf-8")).hexdigest()
            token_id = token.token_id if token is not None else None
            try:
                gate.notify_context_write(
                    ident.session_id,
                    ContextSource.TOOL_OUTPUT,
                    content_hash,
                    writer_id=tool_name,
                    tool_name=tool_name,
                    token_id=token_id,
                )
            except Exception:
                # Provenance tracking must never mask a successful tool call.
                pass

        return output

    return dataclasses.replace(tool, on_invoke_tool=authorizing_invoke)
