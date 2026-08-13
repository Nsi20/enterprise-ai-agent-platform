"""Authoritative RequestContext — single source of identity and tenant isolation truth.

This object is constructed ONCE from the verified JWT claims at the authentication
boundary and then propagated through every layer of the pipeline.

The LLM never decides which tenant it can access — this object does.
No downstream layer may override tenant_id or permissions.
"""

from __future__ import annotations

import uuid
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class RequestContext(BaseModel):
    """Immutable authoritative context propagated through every layer of the pipeline.

    Lifecycle:
        JWT Claims
            ↓  RequestContext.from_jwt_claims()
        RequestContext (frozen)
            ↓  injected via FastAPI Depends / contextvars
        Router → Safety → RBAC → LangGraph → Qdrant / SQL / MCP → Audit
    """

    # ── Identity ───────────────────────────────────────────────────────────────
    trace_id: str = Field(
        default_factory=lambda: f"TRACE-{uuid.uuid4().hex[:8].upper()}",
        description="Unique trace identifier propagated through the full pipeline."
    )
    tenant_id: str = Field(..., description="Verified tenant identifier from JWT. Never from request body.")
    user_id: str = Field(..., description="Verified user identifier from JWT sub claim.")
    role: str = Field(..., description="Enterprise role: ADMIN | MANAGER | ANALYST | EMPLOYEE | AUDITOR")
    department: Optional[str] = Field(default=None, description="User department from JWT custom claim.")
    permissions: List[str] = Field(
        default_factory=list,
        description="Explicit permission list derived from role at authentication time."
    )
    email: Optional[str] = Field(default=None, description="User email from JWT.")

    model_config = {"frozen": True}

    # ── Permission Checks ──────────────────────────────────────────────────────

    def has_permission(self, permission: str) -> bool:
        """Returns True if the verified context holds the requested permission."""
        return permission in self.permissions

    def can_access_node(self, target_node: str) -> bool:
        """Authoritative node access gate — never delegated to the LLM.

        Required permissions per node are defined here, not in the router.
        The router classifies intent; this method enforces whether the
        authenticated identity is allowed to exercise that intent.
        """
        node_permissions: Dict[str, List[str]] = {
            "RAG_SEARCH":        ["rag:read"],
            "SQL_DB":            ["sql:read"],
            "MCP_TOOLS":         ["mcp:execute"],
            "HUMAN_ESCALATION":  ["escalation:create"],
            "DIRECT_REPLY":      [],   # Always permitted — no permissions required
        }
        required = node_permissions.get(target_node, ["*"])
        if not required:
            return True
        return all(p in self.permissions for p in required)

    # ── Factory ────────────────────────────────────────────────────────────────

    @classmethod
    def from_jwt_claims(cls, claims: Dict[str, Any]) -> "RequestContext":
        """Build a RequestContext from verified JWT claims.

        Expected claim keys (Cognito custom attributes):
            sub                 → user_id
            custom:tenant_id    → tenant_id
            custom:role         → role
            custom:department   → department (optional)
            email               → email (optional)
            custom:permissions  → comma-separated permission string (optional)

        The permission list is always re-derived from role by the RBAC engine
        after construction — claims-level permissions are advisory only.
        """
        raw_permissions = claims.get("custom:permissions", "")
        if isinstance(raw_permissions, str) and raw_permissions:
            permissions = [p.strip() for p in raw_permissions.split(",") if p.strip()]
        elif isinstance(raw_permissions, list):
            permissions = raw_permissions
        else:
            permissions = []

        return cls(
            tenant_id=claims.get("custom:tenant_id", "org_unknown"),
            user_id=claims.get("sub", "usr_unknown"),
            role=claims.get("custom:role", "EMPLOYEE"),
            department=claims.get("custom:department"),
            email=claims.get("email"),
            permissions=permissions,
        )

    # ── LangGraph Bridge ───────────────────────────────────────────────────────

    def to_state_dict(self) -> Dict[str, Any]:
        """Serialize identity fields for injection into LangGraph AgentState.

        Returns only the fields that belong in the stateful graph — not the
        full model dump, which would make the state schema opaque.
        """
        return {
            "trace_id":   self.trace_id,
            "tenant_id":  self.tenant_id,
            "user_id":    self.user_id,
            "role":       self.role,
            "department": self.department,
            "permissions": list(self.permissions),
        }
