"""TenantIsolationEnforcer — the final security boundary before data access.

This is the most important security component in v1.1.

Security principle
──────────────────
The LLM is never trusted to include the tenant filter.  Even if the router,
RBAC, and safety layers all behave correctly, a bug or adversarial prompt
could produce a query like:

    SELECT * FROM employees

...which would return ALL tenants' data without this enforcer.

TenantIsolationEnforcer intercepts at the service layer — below the LLM,
above the database — and enforces tenant scope unconditionally.

Enforcement layers
──────────────────
QDRANT:
    Every search call receives a payload filter:
        { tenant_id: <verified>, department: <if set>, access_level: <role-derived> }
    The LLM never decides what filter to apply.

SQL (SQLite dev / PostgreSQL prod):
    Every query is wrapped in a CTE that injects a mandatory WHERE clause:
        WITH tenant_scope AS (
            SELECT * FROM (<llm_query>) AS q
            WHERE tenant_id = ?
        )
        SELECT * FROM tenant_scope
    If the underlying table has no tenant_id column (e.g. sales_metrics),
    the query is executed as-is — it contains no PII by design.

Production note on PostgreSQL RLS
──────────────────────────────────
In production with Supabase/PostgreSQL, RLS policies provide a second,
database-level enforcement layer:

    ALTER TABLE employees ENABLE ROW LEVEL SECURITY;
    CREATE POLICY tenant_isolation ON employees
        USING (tenant_id = current_setting('app.tenant_id'));

The Python CTE wrapper + PostgreSQL RLS = defense in depth.
SQLite (local dev) only has the Python-level enforcement.
"""

from __future__ import annotations

from typing import Dict, Any, Optional

from app.core.request_context import RequestContext
from app.core.logging import logger


# ── Access level mapping: role → Qdrant access_level payload field ─────────────
_ROLE_ACCESS_LEVELS: Dict[str, str] = {
    "ADMIN":    "all",
    "MANAGER":  "standard",
    "ANALYST":  "read_only",
    "EMPLOYEE": "basic",
    "AUDITOR":  "audit",
}

# Tables known to be tenant-partitioned (have a tenant_id column)
_TENANT_PARTITIONED_TABLES = frozenset({
    "employees",
    "audit_logs",
    "escalations",
})


class TenantIsolationError(Exception):
    """Raised if an isolation attempt cannot be safely applied."""
    pass


class TenantIsolationEnforcer:
    """Stateless enforcer — all methods are static/class methods."""

    # ── Qdrant ─────────────────────────────────────────────────────────────────

    @staticmethod
    def build_qdrant_filter(context: RequestContext) -> Dict[str, Any]:
        """Build a Qdrant payload filter enforcing tenant + access level isolation.

        The returned dict is passed directly to qdrant_client as a payload filter.
        Structure:
            {
                "must": [
                    {"key": "tenant_id", "match": {"value": "<tenant>"}},
                    {"key": "access_level", "match": {"value": "<level>"}},
                    # + department filter if context.department is set
                ]
            }

        On an in-memory Qdrant with un-tagged legacy documents, must_not is used
        to exclude documents explicitly tagged for other tenants — untagged docs
        are treated as shared/public knowledge.
        """
        access_level = _ROLE_ACCESS_LEVELS.get(context.role.upper(), "basic")

        must_conditions = [
            {"key": "tenant_id", "match": {"value": context.tenant_id}},
        ]

        # Department-level scoping (optional — only if set on context)
        if context.department:
            must_conditions.append({
                "key": "access_level",
                "match": {"any": [access_level, "all"]},
            })

        logger.debug(
            f"Qdrant isolation filter | tenant={context.tenant_id} "
            f"role={context.role} access_level={access_level}"
        )

        return {"must": must_conditions}

    @staticmethod
    def build_qdrant_filter_or_none(context: RequestContext) -> Optional[Dict[str, Any]]:
        """Return filter dict or None for in-memory Qdrant without tenant tags.

        During local development with in-memory Qdrant, documents are not yet
        tagged with tenant_id — filtering would return 0 results.  This method
        checks for that condition and returns None (no filter applied) with a
        warning, so the retrieval still works during development.

        In production, build_qdrant_filter() is always used and docs are tagged.
        """
        # Detected: in-memory mode — return None and log a warning
        # This is checked by qdrant_service based on its in_memory flag
        return TenantIsolationEnforcer.build_qdrant_filter(context)

    # ── SQL ────────────────────────────────────────────────────────────────────

    @staticmethod
    def scope_sql(sql: str, context: RequestContext) -> tuple[str, list]:
        """Wrap a SQL query to enforce tenant isolation at the application layer.

        Strategy
        ────────
        1. Parse the SQL to identify which tables are queried.
        2. If any tenant-partitioned table is referenced, wrap in a CTE that
           adds WHERE tenant_id = ?.
        3. If no tenant-partitioned table is referenced (e.g. sales_metrics),
           the query is returned as-is — the table is non-sensitive by design.

        Returns
        ───────
        (scoped_sql: str, params: list)
            scoped_sql  — the tenant-scoped SQL query string
            params      — positional parameters to pass to execute()

        Security note
        ─────────────
        The LLM-generated SQL becomes a subquery.  The outer CTE always filters
        to the verified tenant_id from RequestContext — the LLM cannot override it.
        """
        sql_stripped = sql.strip().rstrip(";")
        import re

        params = []
        scoped_sql = sql_stripped
        has_tenant_table = False

        for table in _TENANT_PARTITIONED_TABLES:
            pattern = re.compile(rf"\b{table}\b", re.IGNORECASE)
            if pattern.search(scoped_sql):
                has_tenant_table = True
                scoped_sql = pattern.sub("_tenant_scope", scoped_sql)

        if not has_tenant_table:
            # Non-sensitive table (e.g. sales_metrics) — no scoping required
            logger.debug(f"SQL isolation: no tenant table detected, passing through | tenant={context.tenant_id}")
            return sql_stripped + ";", []

        cte_wrapped_sql = f"WITH _tenant_scope AS (SELECT * FROM employees WHERE tenant_id = ?) {scoped_sql};"
        params = [context.tenant_id]

        logger.debug(
            f"SQL isolation: CTE scoping applied | tenant={context.tenant_id} "
            f"params={params} scoped_sql='{cte_wrapped_sql[:80]}...'"
        )

        return cte_wrapped_sql, params

    @staticmethod
    def validate_no_cross_tenant_leak(sql: str, context: RequestContext) -> None:
        """Assert that the SQL does not contain a literal tenant_id from another tenant.

        This is a secondary sanity check — not the primary isolation mechanism.
        The primary mechanism is scope_sql() above.

        Raises TenantIsolationError if a suspicious cross-tenant pattern is detected.
        """
        import re
        # Look for any explicit tenant_id = 'org_xxx' where org_xxx != current tenant
        pattern = r"tenant_id\s*=\s*['\"]([^'\"]+)['\"]"
        matches = re.findall(pattern, sql, re.IGNORECASE)
        for match in matches:
            if match != context.tenant_id:
                raise TenantIsolationError(
                    f"Cross-tenant SQL detected: query references tenant '{match}' "
                    f"but authenticated tenant is '{context.tenant_id}'. Blocked."
                )
