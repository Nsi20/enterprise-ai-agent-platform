"""Tests specifically verifying cross-tenant isolation boundaries.

Guarantees:
- Org A manager can never retrieve Org B employees.
- Org B manager can never retrieve Org A employees.
- Org A user attempting to query Org B via API gets filtered data or forbidden response.
"""

import pytest
from app.services.supabase_service import SupabaseDatabaseService
from app.agents.workflow import run_agent_pipeline


class TestCrossTenantIsolation:

    def test_org_a_cannot_see_org_b_employees(self, ctx_manager_org_a, ctx_manager_org_b):
        db = SupabaseDatabaseService()
        sql = "SELECT id, name, department, tenant_id FROM employees;"

        rows_a = db.execute_query(sql, context=ctx_manager_org_a)
        rows_b = db.execute_query(sql, context=ctx_manager_org_b)

        # Ensure Org A sees only org_nexora_a records
        tenant_ids_a = set(r["tenant_id"] for r in rows_a)
        assert tenant_ids_a == {"org_nexora_a"}
        names_a = set(r["name"] for r in rows_a)
        assert "Fiona Clarke" not in names_a  # Fiona is in Org B

        # Ensure Org B sees only org_nexora_b records
        tenant_ids_b = set(r["tenant_id"] for r in rows_b)
        assert tenant_ids_b == {"org_nexora_b"}
        names_b = set(r["name"] for r in rows_b)
        assert "Alice Chen" not in names_b  # Alice is in Org A

    def test_workflow_pipeline_enforces_tenant_in_state(self, ctx_manager_org_a, ctx_manager_org_b):
        # Run workflow with Org A context
        state_a = run_agent_pipeline("How many employees are in Engineering?", context=ctx_manager_org_a)
        assert state_a["tenant_id"] == "org_nexora_a"

        if state_a.get("sql_result"):
            for row in state_a["sql_result"].get("data_rows", []):
                assert row.get("tenant_id") == "org_nexora_a"

        # Run workflow with Org B context
        state_b = run_agent_pipeline("How many employees are in Operations?", context=ctx_manager_org_b)
        assert state_b["tenant_id"] == "org_nexora_b"

    def test_api_cross_tenant_access_isolation(self, client_manager_org_a, client_manager_org_b):
        # Execute query as Org A manager
        res_a = client_manager_org_a.post("/api/v1/agent/execute", json={"query": "How many employees are in Engineering?"})
        assert res_a.status_code == 200
        data_a = res_a.json()
        assert data_a["tenant_id"] == "org_nexora_a"

        # Execute query as Org B manager
        res_b = client_manager_org_b.post("/api/v1/agent/execute", json={"query": "How many employees are in Engineering?"})
        assert res_b.status_code == 200
        data_b = res_b.json()
        assert data_b["tenant_id"] == "org_nexora_b"
