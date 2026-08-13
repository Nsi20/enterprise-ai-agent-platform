"""Per-tenant policy configuration.

Purpose
───────
Different tenants may have different operational constraints — a financial
services tenant might have a lower transfer approval threshold than a tech
startup tenant.  TenantPolicy provides a safe, read-only interface for
retrieving these overrides without exposing the raw config store.

In v1.1 this is backed by an in-memory dict (fast, no external dependency).
In production, this would query a Supabase `tenant_policies` table,
with caching in Redis.

Policy fields
─────────────
max_transfer_amount   Overrides the global safety threshold (default: 500.00)
allowed_nodes         Restricts which nodes the tenant may use (default: all)
audit_retention_days  How long audit logs are retained for this tenant
require_mfa           Whether MFA is enforced for high-risk operations
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass(frozen=True)
class TenantPolicy:
    """Immutable policy configuration for a single tenant."""

    tenant_id: str
    max_transfer_amount: float = 500.00
    allowed_nodes: List[str] = field(
        default_factory=lambda: ["RAG_SEARCH", "SQL_DB", "MCP_TOOLS", "HUMAN_ESCALATION", "DIRECT_REPLY"]
    )
    audit_retention_days: int = 90
    require_mfa: bool = False

    def allows_node(self, node: str) -> bool:
        return node in self.allowed_nodes


# ── Policy Registry ────────────────────────────────────────────────────────────
# Tenant-specific overrides.  Tenants not listed use DEFAULT_POLICY.

_TENANT_POLICIES: Dict[str, TenantPolicy] = {
    "org_nexora_a": TenantPolicy(
        tenant_id="org_nexora_a",
        max_transfer_amount=500.00,
        audit_retention_days=365,
        require_mfa=False,
    ),
    "org_nexora_b": TenantPolicy(
        tenant_id="org_nexora_b",
        max_transfer_amount=250.00,   # stricter financial controls
        audit_retention_days=180,
        require_mfa=True,
    ),
}

_DEFAULT_POLICY = TenantPolicy(
    tenant_id="default",
    max_transfer_amount=500.00,
)


class TenantPolicyStore:
    """Read-only interface for retrieving per-tenant policies."""

    @staticmethod
    def get(tenant_id: str) -> TenantPolicy:
        """Return the policy for the given tenant, falling back to the default."""
        return _TENANT_POLICIES.get(tenant_id, _DEFAULT_POLICY)

    @staticmethod
    def get_transfer_limit(tenant_id: str) -> float:
        return TenantPolicyStore.get(tenant_id).max_transfer_amount

    @staticmethod
    def is_node_allowed(tenant_id: str, node: str) -> bool:
        return TenantPolicyStore.get(tenant_id).allows_node(node)
