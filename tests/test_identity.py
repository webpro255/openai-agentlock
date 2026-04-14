from types import SimpleNamespace

from openai_agentlock.identity import Identity, default_identity_resolver


def _ctx(inner):
    return SimpleNamespace(context=inner)


def test_empty_when_context_is_none():
    out = default_identity_resolver(SimpleNamespace(context=None))
    assert out == Identity()


def test_returns_identity_as_is():
    ident = Identity(user_id="u1", role="reader", session_id="s1")
    assert default_identity_resolver(_ctx(ident)) is ident


def test_mapping_extracts_fields():
    out = default_identity_resolver(_ctx({"user_id": "u1", "role": "admin"}))
    assert out.user_id == "u1"
    assert out.role == "admin"
    assert out.session_id == ""
    assert out.metadata == {}


def test_mapping_with_metadata():
    out = default_identity_resolver(
        _ctx({"user_id": "u", "role": "r", "metadata": {"tenant": "t1"}})
    )
    assert out.metadata == {"tenant": "t1"}


def test_object_attributes():
    host = SimpleNamespace(user_id="u1", role="writer", session_id="", metadata={})
    out = default_identity_resolver(_ctx(host))
    assert out.user_id == "u1"
    assert out.role == "writer"


def test_unrelated_object_falls_back_to_empty():
    host = SimpleNamespace(other="x")
    assert default_identity_resolver(_ctx(host)) == Identity()


def test_no_context_attr():
    assert default_identity_resolver(SimpleNamespace()) == Identity()
