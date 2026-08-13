"""Tests for RBAC Policy Engine — role permission mapping and node access control."""

import pytest
from app.auth.rbac import RBACPolicy, AuthorizationError, UserRole
from app.core.request_context import RequestContext


class TestRBACPermissions:

    def test_admin_has_all_permissions(self, ctx_admin_org_a):
        assert RBACPolicy.can(ctx_admin_org_a, "RAG_SEARCH") is True
        assert RBACPolicy.can(ctx_admin_org_a, "SQL_DB") is True
        assert RBACPolicy.can(ctx_admin_org_a, "MCP_TOOLS") is True
        assert RBACPolicy.can(ctx_admin_org_a, "HUMAN_ESCALATION") is True
        assert RBACPolicy.can(ctx_admin_org_a, "DIRECT_REPLY") is True

    def test_manager_permissions(self, ctx_manager_org_a):
        assert RBACPolicy.can(ctx_manager_org_a, "RAG_SEARCH") is True
        assert RBACPolicy.can(ctx_manager_org_a, "SQL_DB") is True
        assert RBACPolicy.can(ctx_manager_org_a, "MCP_TOOLS") is True
        assert RBACPolicy.can(ctx_manager_org_a, "HUMAN_ESCALATION") is True
        assert RBACPolicy.can(ctx_manager_org_a, "DIRECT_REPLY") is True

    def test_analyst_cannot_access_mcp_or_escalation(self, ctx_analyst_org_a):
        assert RBACPolicy.can(ctx_analyst_org_a, "RAG_SEARCH") is True
        assert RBACPolicy.can(ctx_analyst_org_a, "SQL_DB") is True
        assert RBACPolicy.can(ctx_analyst_org_a, "MCP_TOOLS") is False
        assert RBACPolicy.can(ctx_analyst_org_a, "HUMAN_ESCALATION") is False
        assert RBACPolicy.can(ctx_analyst_org_a, "DIRECT_REPLY") is True

    def test_employee_cannot_access_sql_mcp_escalation(self, ctx_employee_org_a):
        assert RBACPolicy.can(ctx_employee_org_a, "RAG_SEARCH") is True
        assert RBACPolicy.can(ctx_employee_org_a, "SQL_DB") is False
        assert RBACPolicy.can(ctx_employee_org_a, "MCP_TOOLS") is False
        assert RBACPolicy.can(ctx_employee_org_a, "HUMAN_ESCALATION") is False
        assert RBACPolicy.can(ctx_employee_org_a, "DIRECT_REPLY") is True

    def test_enforce_raises_authorization_error(self, ctx_employee_org_a):
        with pytest.raises(AuthorizationError) as exc_info:
            RBACPolicy.enforce(ctx_employee_org_a, "SQL_DB")
        assert "RBAC denied" in str(exc_info.value)
        assert "EMPLOYEE" in str(exc_info.value)

    def test_enforce_passes_for_allowed_node(self, ctx_manager_org_a):
        # Should not raise any exception
        RBACPolicy.enforce(ctx_manager_org_a, "SQL_DB")

    def test_enrich_context_permissions(self):
        # Context with raw/empty permissions
        raw_ctx = RequestContext(tenant_id="org_a", user_id="usr_01", role="ANALYST", permissions=[])
        enriched = RBACPolicy.enrich_context_permissions(raw_ctx)
        assert "rag:read" in enriched.permissions
        assert "sql:read" in enriched.permissions
        assert "mcp:execute" not in enriched.permissions
