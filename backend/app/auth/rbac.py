"""RBAC Policy Engine — role-based authorization, fully derived from RequestContext.

Design
──────
Authorization is separated from intent classification:
    - Router:   "What does the user want?"
    - RBACPolicy: "Is this identity allowed to do it?"

The permission matrix is the single authoritative definition.
It is not stored in the JWT (advisory only) — it is enforced here,
at every authorization gate, using only the verified role in RequestContext.

Role Hierarchy
──────────────
ADMIN     → governed full access (all nodes, all risk levels)
MANAGER   → operational access (RAG, SQL, MCP, Escalation, Direct)
ANALYST   → read-only access (RAG, SQL, Direct — no MCP writes)
EMPLOYEE  → minimal access (RAG, Direct only)
AUDITOR   → read-only audit access (RAG, Direct — no SQL writes or MCP)
"""

from __future__ import annotations

from enum import Enum
from typing import Dict, List, Set

from app.core.request_context import RequestContext


# ── Role Definitions ───────────────────────────────────────────────────────────

class UserRole(str, Enum):
    ADMIN    = "ADMIN"
    MANAGER  = "MANAGER"
    ANALYST  = "ANALYST"
    EMPLOYEE = "EMPLOYEE"
    AUDITOR  = "AUDITOR"


# ── Permission → Node mapping ──────────────────────────────────────────────────
# Each role is granted an explicit, exhaustive set of permissions.
# Permissions follow the pattern: <resource>:<action>

ROLE_PERMISSIONS: Dict[UserRole, List[str]] = {
    UserRole.ADMIN: [
        "rag:read",
        "sql:read",
        "sql:write",
        "mcp:execute",
        "escalation:create",
        "escalation:resolve",
        "admin:all",
        "audit:read",
    ],
    UserRole.MANAGER: [
        "rag:read",
        "sql:read",
        "mcp:execute",
        "escalation:create",
        "audit:read",
    ],
    UserRole.ANALYST: [
        "rag:read",
        "sql:read",
        "audit:read",
    ],
    UserRole.EMPLOYEE: [
        "rag:read",
    ],
    UserRole.AUDITOR: [
        "rag:read",
        "audit:read",
    ],
}

# Node → required permission.  Empty list = always permitted.
NODE_REQUIRED_PERMISSIONS: Dict[str, List[str]] = {
    "RAG_SEARCH":       ["rag:read"],
    "SQL_DB":           ["sql:read"],
    "MCP_TOOLS":        ["mcp:execute"],
    "HUMAN_ESCALATION": ["escalation:create"],
    "DIRECT_REPLY":     [],
}


# ── RBAC Policy Engine ─────────────────────────────────────────────────────────

class AuthorizationError(Exception):
    """Raised when RBAC denies access to a node or action."""
    pass


class RBACPolicy:
    """Stateless authorization engine.  All methods are classmethods — no state."""

    @classmethod
    def permissions_for_role(cls, role: str) -> List[str]:
        """Return the canonical permission list for a given role string."""
        try:
            user_role = UserRole(role.upper())
        except ValueError:
            return []
        return list(ROLE_PERMISSIONS.get(user_role, []))

    @classmethod
    def can(cls, context: RequestContext, target_node: str) -> bool:
        """Return True if the authenticated context may execute the target node.

        Authorization logic:
        1. Derive the canonical permission set from the verified role.
        2. Check that all permissions required by the target node are present.

        We deliberately re-derive permissions from role rather than trusting
        the permissions list in the JWT claim — the JWT is advisory; role is
        the authoritative source.
        """
        role_permissions: Set[str] = set(cls.permissions_for_role(context.role))
        required: List[str] = NODE_REQUIRED_PERMISSIONS.get(target_node, ["*"])

        if not required:
            return True  # DIRECT_REPLY — always permitted

        if "*" in required:
            return False  # Unknown node — deny by default

        return all(perm in role_permissions for perm in required)

    @classmethod
    def enforce(cls, context: RequestContext, target_node: str) -> None:
        """Assert access or raise AuthorizationError with a structured reason.

        Use this in nodes and services where a hard failure is correct behaviour.
        For soft-gating (returning a decision), use can() directly.
        """
        if not cls.can(context, target_node):
            raise AuthorizationError(
                f"RBAC denied: role='{context.role}' user='{context.user_id}' "
                f"tenant='{context.tenant_id}' target_node='{target_node}'. "
                f"Required: {NODE_REQUIRED_PERMISSIONS.get(target_node)}."
            )

    @classmethod
    def enrich_context_permissions(cls, context: RequestContext) -> RequestContext:
        """Return a new RequestContext with permissions derived from role.

        Called once at auth time to stamp the canonical permission list.
        This replaces whatever the JWT claim contained — role is authoritative.
        """
        canonical_permissions = cls.permissions_for_role(context.role)
        return context.model_copy(update={"permissions": canonical_permissions})
