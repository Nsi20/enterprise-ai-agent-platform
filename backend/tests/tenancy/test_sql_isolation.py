"""Tests for SQL TenantIsolationEnforcer and CTE wrapper query scoping."""

import pytest
from app.tenancy.isolation import TenantIsolationEnforcer, TenantIsolationError
from app.services.supabase_service import SupabaseDatabaseService
from app.core.request_context import RequestContext


class TestSQLTenantIsolation:

    def test_scope_sql_wraps_tenant_partitioned_table(self, ctx_manager_org_a):
        sql = "SELECT id, name, department, salary FROM employees WHERE department = 'Engineering';"
        scoped_sql, params = TenantIsolationEnforcer.scope_sql(sql, ctx_manager_org_a)

        assert "WITH _tenant_scope AS" in scoped_sql
        assert "WHERE tenant_id = ?" in scoped_sql
        assert params == ["org_nexora_a"]

    def test_scope_sql_passes_non_tenant_table_unwrapped(self, ctx_manager_org_a):
        sql = "SELECT quarter, revenue FROM sales_metrics;"
        scoped_sql, params = TenantIsolationEnforcer.scope_sql(sql, ctx_manager_org_a)

        assert "WITH _tenant_scope AS" not in scoped_sql
        assert params == []

    def test_detect_cross_tenant_literal_leak(self, ctx_manager_org_a):
        # org_a user attempting to query tenant_id = 'org_nexora_b' explicitly
        malicious_sql = "SELECT * FROM employees WHERE tenant_id = 'org_nexora_b';"
        with pytest.raises(TenantIsolationError) as exc:
            TenantIsolationEnforcer.validate_no_cross_tenant_leak(malicious_sql, ctx_manager_org_a)
        assert "Cross-tenant SQL detected" in str(exc.value)

    def test_execute_query_with_context_scopes_results(self, ctx_manager_org_a):
        db = SupabaseDatabaseService()
        sql = "SELECT id, name, department, tenant_id FROM employees;"
        rows = db.execute_query(sql, context=ctx_manager_org_a)

        assert len(rows) > 0
        for row in rows:
            assert row["tenant_id"] == "org_nexora_a"

    def test_execute_query_blocks_write_operations(self, ctx_manager_org_a):
        db = SupabaseDatabaseService()
        destructive_sql = "DELETE FROM employees WHERE id = 1;"
        with pytest.raises(ValueError, match="SQL Security Violation"):
            db.execute_query(destructive_sql, context=ctx_manager_org_a)
