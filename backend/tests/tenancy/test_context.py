"""Tests for RequestContext construction, factory methods, and state serialization."""

import pytest
from app.core.request_context import RequestContext


class TestRequestContextConstruction:

    def test_direct_construction(self):
        """RequestContext can be built directly with required fields."""
        ctx = RequestContext(tenant_id="org_a", user_id="usr_001", role="MANAGER")
        assert ctx.tenant_id == "org_a"
        assert ctx.user_id == "usr_001"
        assert ctx.role == "MANAGER"
        assert ctx.department is None
        assert ctx.permissions == []

    def test_trace_id_auto_generated(self):
        """trace_id is auto-generated and starts with TRACE-."""
        ctx = RequestContext(tenant_id="org_a", user_id="usr_001", role="MANAGER")
        assert ctx.trace_id.startswith("TRACE-")
        assert len(ctx.trace_id) > 6

    def test_trace_ids_are_unique(self):
        """Each RequestContext gets a unique trace_id."""
        ctx1 = RequestContext(tenant_id="org_a", user_id="usr_001", role="MANAGER")
        ctx2 = RequestContext(tenant_id="org_a", user_id="usr_001", role="MANAGER")
        assert ctx1.trace_id != ctx2.trace_id

    def test_frozen_model(self):
        """RequestContext is immutable — mutation raises an error."""
        ctx = RequestContext(tenant_id="org_a", user_id="usr_001", role="MANAGER")
        with pytest.raises(Exception):
            ctx.tenant_id = "org_b"  # type: ignore


class TestFromJwtClaims:

    def test_standard_cognito_claims(self):
        """from_jwt_claims() correctly extracts all Cognito claim fields."""
        claims = {
            "sub":                "usr_test_01",
            "email":              "test@org-a.internal",
            "custom:tenant_id":   "org_nexora_a",
            "custom:role":        "MANAGER",
            "custom:department":  "Engineering",
            "custom:permissions": "rag:read,sql:read",
        }
        ctx = RequestContext.from_jwt_claims(claims)

        assert ctx.user_id     == "usr_test_01"
        assert ctx.email       == "test@org-a.internal"
        assert ctx.tenant_id   == "org_nexora_a"
        assert ctx.role        == "MANAGER"
        assert ctx.department  == "Engineering"
        assert "rag:read"      in ctx.permissions
        assert "sql:read"      in ctx.permissions

    def test_missing_optional_fields_default_gracefully(self):
        """Missing optional claims produce safe defaults."""
        claims = {"sub": "usr_002", "custom:tenant_id": "org_a", "custom:role": "EMPLOYEE"}
        ctx = RequestContext.from_jwt_claims(claims)

        assert ctx.user_id    == "usr_002"
        assert ctx.department is None
        assert ctx.email      is None
        assert ctx.permissions == []

    def test_missing_tenant_id_defaults_to_org_unknown(self):
        """Missing tenant_id defaults to 'org_unknown' — never crosses to another tenant."""
        claims = {"sub": "usr_003", "custom:role": "EMPLOYEE"}
        ctx = RequestContext.from_jwt_claims(claims)
        assert ctx.tenant_id == "org_unknown"

    def test_permissions_as_comma_string(self):
        """Comma-separated permissions string is split correctly."""
        claims = {
            "sub": "u", "custom:tenant_id": "t", "custom:role": "ANALYST",
            "custom:permissions": "rag:read, sql:read, audit:read",
        }
        ctx = RequestContext.from_jwt_claims(claims)
        assert set(ctx.permissions) == {"rag:read", "sql:read", "audit:read"}

    def test_permissions_as_list(self):
        """Permissions provided as a list are accepted directly."""
        claims = {
            "sub": "u", "custom:tenant_id": "t", "custom:role": "ANALYST",
            "custom:permissions": ["rag:read", "sql:read"],
        }
        ctx = RequestContext.from_jwt_claims(claims)
        assert "rag:read" in ctx.permissions
        assert "sql:read" in ctx.permissions


class TestPermissionChecks:

    def test_has_permission_true(self):
        ctx = RequestContext(tenant_id="t", user_id="u", role="MANAGER", permissions=["rag:read", "sql:read"])
        assert ctx.has_permission("rag:read") is True

    def test_has_permission_false(self):
        ctx = RequestContext(tenant_id="t", user_id="u", role="EMPLOYEE", permissions=["rag:read"])
        assert ctx.has_permission("sql:read") is False

    def test_can_access_node_direct_reply_always_permitted(self):
        """DIRECT_REPLY requires no permissions."""
        ctx = RequestContext(tenant_id="t", user_id="u", role="EMPLOYEE", permissions=[])
        assert ctx.can_access_node("DIRECT_REPLY") is True

    def test_can_access_node_rag_requires_permission(self):
        ctx_with = RequestContext(tenant_id="t", user_id="u", role="MANAGER", permissions=["rag:read"])
        ctx_without = RequestContext(tenant_id="t", user_id="u", role="EMPLOYEE", permissions=[])
        assert ctx_with.can_access_node("RAG_SEARCH") is True
        assert ctx_without.can_access_node("RAG_SEARCH") is False

    def test_can_access_unknown_node_denied(self):
        """Unknown node names are denied by default."""
        ctx = RequestContext(tenant_id="t", user_id="u", role="ADMIN", permissions=["admin:all"])
        assert ctx.can_access_node("UNKNOWN_NODE") is False


class TestToStateDict:

    def test_to_state_dict_contains_required_keys(self):
        """to_state_dict() returns all LangGraph AgentState identity keys."""
        ctx = RequestContext(
            tenant_id="org_a", user_id="usr_001", role="MANAGER",
            department="Engineering", permissions=["rag:read"],
        )
        state = ctx.to_state_dict()

        assert "trace_id"    in state
        assert "tenant_id"   in state
        assert "user_id"     in state
        assert "role"        in state
        assert "department"  in state
        assert "permissions" in state

    def test_to_state_dict_values_match_context(self):
        ctx = RequestContext(
            tenant_id="org_nexora_a", user_id="usr_001", role="ANALYST",
            department="Finance", permissions=["rag:read", "sql:read"],
        )
        state = ctx.to_state_dict()

        assert state["tenant_id"]  == "org_nexora_a"
        assert state["user_id"]    == "usr_001"
        assert state["role"]       == "ANALYST"
        assert state["department"] == "Finance"
        assert "rag:read" in state["permissions"]

    def test_to_state_dict_permissions_is_list_not_tuple(self):
        """permissions must be a list (TypedDict compatibility)."""
        ctx = RequestContext(tenant_id="t", user_id="u", role="MANAGER", permissions=["x"])
        state = ctx.to_state_dict()
        assert isinstance(state["permissions"], list)
