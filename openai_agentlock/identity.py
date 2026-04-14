"""Identity resolution for locked tool calls.

The AgentLock gate needs ``user_id`` and ``role`` to evaluate a tool call.
Those values live in the host application, not in the model call, so the
caller must pass them through ``RunContextWrapper.context``. An
``IdentityResolver`` turns whatever the host puts there into an
``Identity``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


@dataclass(frozen=True)
class Identity:
    """Caller identity passed to ``gate.authorize``."""

    user_id: str = ""
    role: str = ""
    session_id: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class IdentityResolver(Protocol):
    """Callable that extracts an ``Identity`` from a tool context."""

    def __call__(self, ctx: Any) -> Identity: ...


_EMPTY = Identity()


def default_identity_resolver(ctx: Any) -> Identity:
    """Extract an ``Identity`` from the run context.

    Resolution order:

    1. ``ctx.context`` is already an ``Identity``.
    2. ``ctx.context`` is a mapping with any of ``user_id`` / ``role`` /
       ``session_id``.
    3. ``ctx.context`` is an object with those attributes.
    4. Fallback to an empty identity (which the gate treats as
       unauthenticated).
    """

    inner = getattr(ctx, "context", None)
    if inner is None:
        return _EMPTY

    if isinstance(inner, Identity):
        return inner

    if isinstance(inner, dict):
        return Identity(
            user_id=str(inner.get("user_id", "") or ""),
            role=str(inner.get("role", "") or ""),
            session_id=str(inner.get("session_id", "") or ""),
            metadata=dict(inner.get("metadata", {}) or {}),
        )

    user_id = getattr(inner, "user_id", "") or ""
    role = getattr(inner, "role", "") or ""
    session_id = getattr(inner, "session_id", "") or ""
    metadata = getattr(inner, "metadata", {}) or {}
    if not (user_id or role or session_id):
        return _EMPTY
    return Identity(
        user_id=str(user_id),
        role=str(role),
        session_id=str(session_id),
        metadata=dict(metadata),
    )
