from agentlock import AgentLockPermissions, AuthorizationGate

from openai_agentlock.denial import default_denial_formatter


def _gate_with(tool: str, perms: AgentLockPermissions) -> AuthorizationGate:
    g = AuthorizationGate()
    g.register_tool(tool, perms)
    return g


def test_formats_role_denial():
    gate = _gate_with("t", AgentLockPermissions(allowed_roles=["admin"]))
    result = gate.authorize("t", user_id="u", role="other", parameters={})
    msg = default_denial_formatter("t", result)
    assert "denied" in msg
    assert "insufficient_role" in msg
    assert "admin" in msg
    assert msg.endswith(".")


def test_formats_unauthenticated_denial():
    gate = _gate_with("t", AgentLockPermissions(requires_auth=True))
    result = gate.authorize("t", user_id="", role="", parameters={})
    msg = default_denial_formatter("t", result)
    assert "not_authenticated" in msg


def test_audit_id_in_message():
    gate = _gate_with("t", AgentLockPermissions(allowed_roles=["admin"]))
    result = gate.authorize("t", user_id="u", role="other", parameters={})
    msg = default_denial_formatter("t", result)
    assert "audit_id=" in msg
