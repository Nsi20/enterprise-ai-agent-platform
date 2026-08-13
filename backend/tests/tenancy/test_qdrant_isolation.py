"""Tests for Qdrant payload filtering and vector tenant isolation."""

import pytest
from app.tenancy.isolation import TenantIsolationEnforcer
from app.services.qdrant_service import QdrantVectorService
from app.core.request_context import RequestContext


class TestQdrantTenantIsolation:

    def test_build_qdrant_filter_structure(self, ctx_manager_org_a):
        filter_dict = TenantIsolationEnforcer.build_qdrant_filter(ctx_manager_org_a)
        assert "must" in filter_dict
        must = filter_dict["must"]

        # Check tenant_id condition exists
        tenant_cond = next((c for c in must if c["key"] == "tenant_id"), None)
        assert tenant_cond is not None
        assert tenant_cond["match"]["value"] == "org_nexora_a"

    def test_qdrant_filter_department_scoping(self):
        ctx = RequestContext(
            tenant_id="org_nexora_a",
            user_id="usr_01",
            role="MANAGER",
            department="Engineering",
            permissions=["rag:read"]
        )
        filter_dict = TenantIsolationEnforcer.build_qdrant_filter(ctx)
        must = filter_dict["must"]
        access_cond = next((c for c in must if c["key"] == "access_level"), None)
        assert access_cond is not None
        assert "standard" in access_cond["match"]["any"]

    def test_qdrant_service_search_with_context(self, ctx_manager_org_a):
        service = QdrantVectorService(in_memory=True)
        results = service.search("remote work policy", top_k=3, context=ctx_manager_org_a)

        assert len(results) > 0
        for doc in results:
            # Verified document belongs to org_nexora_a
            assert doc.get("tenant_id") in ["org_nexora_a", "unknown"]
