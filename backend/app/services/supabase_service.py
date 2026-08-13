"""Supabase & PostgreSQL Relational Database Service Integration.

v1.1 changes
────────────
- execute_query() now accepts an optional RequestContext.
- TenantIsolationEnforcer.scope_sql() wraps queries targeting tenant-partitioned
  tables with a mandatory WHERE tenant_id = ? CTE.
- The LLM-generated SQL becomes a subquery of the tenant-scoped CTE.
- validate_no_cross_tenant_leak() provides secondary cross-tenant detection.

Database schema note
─────────────────────
employees table has a tenant_id column (added in v1.1 seed).
sales_metrics table is non-sensitive aggregate data — no tenant_id column.
TenantIsolationEnforcer automatically detects which tables need scoping.

Production (Supabase/PostgreSQL)
─────────────────────────────────
In production, RLS policies are the second enforcement layer:

    ALTER TABLE employees ENABLE ROW LEVEL SECURITY;
    CREATE POLICY tenant_isolation ON employees
        USING (tenant_id = current_setting('app.tenant_id'));

Python CTE wrapper + PostgreSQL RLS = defense in depth.
SQLite (local dev) has only the Python-level CTE enforcement.
"""

import sqlite3
import json
import os
import re
from typing import Dict, Any, List, Optional

from app.core.config import settings
from app.core.logging import logger
from app.core.request_context import RequestContext
from app.tenancy.isolation import TenantIsolationEnforcer, TenantIsolationError


class SupabaseDatabaseService:
    """Relational SQL Database Service with tenant isolation and query validation."""

    def __init__(self):
        logger.info("Initializing Supabase / Relational SQL Database Service.")
        self.conn = sqlite3.connect(":memory:", check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_schema_and_seed()

    def _init_schema_and_seed(self):
        """Create enterprise schema and seed sample data.

        v1.1: employees table gains tenant_id column.
        Seeds data for both org_nexora_a and org_nexora_b to enable
        cross-tenant isolation tests.
        """
        cursor = self.conn.cursor()

        # Employees Table — v1.1 adds tenant_id
        cursor.execute("""
            CREATE TABLE employees (
                id          INTEGER PRIMARY KEY,
                name        TEXT    NOT NULL,
                department  TEXT    NOT NULL,
                role        TEXT    NOT NULL,
                salary      REAL    NOT NULL,
                status      TEXT    NOT NULL,
                tenant_id   TEXT    NOT NULL DEFAULT 'org_nexora_a'
            );
        """)

        # Sales Metrics — non-sensitive aggregate, no tenant_id
        cursor.execute("""
            CREATE TABLE sales_metrics (
                quarter     TEXT PRIMARY KEY,
                revenue     REAL NOT NULL,
                target      REAL NOT NULL,
                growth_rate REAL NOT NULL
            );
        """)

        # Load seed employees
        possible_seed_paths = [
            os.path.join("data", "seed", "employees.json"),
            os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "data", "seed", "employees.json")),
            os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "data", "seed", "employees.json")),
        ]
        seed_path = None
        for p in possible_seed_paths:
            if os.path.exists(p):
                seed_path = p
                break

        if seed_path and os.path.exists(seed_path):
            with open(seed_path, "r", encoding="utf-8") as f:
                employees = json.load(f)
            for emp in employees:
                cursor.execute(
                    "INSERT INTO employees (id, name, department, role, salary, status, tenant_id) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?);",
                    (
                        emp["id"], emp["name"], emp["department"],
                        emp["role"], emp["salary"], emp["status"],
                        emp.get("tenant_id", "org_nexora_a"),
                    ),
                )
        else:
            # Inline seed — org_nexora_a employees
            org_a_employees = [
                (1, "Alice Chen",    "Engineering", "Senior Engineer",  95000, "active", "org_nexora_a"),
                (2, "Bob Patel",     "Engineering", "Engineer",         78000, "active", "org_nexora_a"),
                (3, "Carol Wu",      "Engineering", "Lead Engineer",   110000, "active", "org_nexora_a"),
                (4, "Diana Osei",    "Finance",     "Analyst",          72000, "active", "org_nexora_a"),
                (5, "Ethan Moore",   "Marketing",   "Manager",          85000, "active", "org_nexora_a"),
                # org_nexora_b employees — must NEVER appear in org_a queries
                (6, "Fiona Clarke",  "Operations",  "Manager",          90000, "active", "org_nexora_b"),
                (7, "George Adams",  "Support",     "Engineer",         68000, "active", "org_nexora_b"),
            ]
            cursor.executemany(
                "INSERT INTO employees (id, name, department, role, salary, status, tenant_id) "
                "VALUES (?, ?, ?, ?, ?, ?, ?);",
                org_a_employees,
            )

        # Seed Sales Metrics (shared, non-sensitive)
        cursor.executemany(
            "INSERT INTO sales_metrics (quarter, revenue, target, growth_rate) VALUES (?, ?, ?, ?);",
            [
                ("Q1 2026", 4200000.0, 4000000.0, 0.12),
                ("Q2 2026", 4850000.0, 4500000.0, 0.15),
                ("Q3 2026", 5100000.0, 5000000.0, 0.18),
            ],
        )

        self.conn.commit()
        logger.info("Enterprise relational schema initialized (multi-tenant seed applied).")

    # ── Read-only Validation ───────────────────────────────────────────────────

    def validate_read_only(self, sql: str) -> bool:
        """Validate that the query is a read-only SELECT statement."""
        sql_lower = sql.lower().strip()
        if not sql_lower.startswith(("select", "with")):
            return False
        forbidden = ["insert", "update", "delete", "drop", "truncate", "alter", "create", ";--"]
        for term in forbidden:
            if re.search(r"\b" + re.escape(term) + r"\b", sql_lower):
                return False
        return True

    # ── Tenant-Isolated Query Execution ────────────────────────────────────────

    def execute_query(
        self,
        sql: str,
        context: Optional[RequestContext] = None,
    ) -> List[Dict[str, Any]]:
        """Execute a validated, tenant-scoped SQL query.

        Flow:
            1. Read-only validation (blocks INSERT/UPDATE/DELETE/DROP)
            2. Cross-tenant leak detection (secondary guard)
            3. Tenant scope injection via CTE / subquery wrapper (primary isolation)
            4. SQLite execution with parameterized binding

        Args:
            sql:     SQL query string (may be LLM-generated — treated as untrusted)
            context: Authenticated RequestContext.  When provided, tenant isolation
                     is enforced.  When None (legacy/test path), query runs as-is
                     with a warning.
        """
        if not self.validate_read_only(sql):
            raise ValueError(
                f"SQL Security Violation: Query is not a read-only SELECT: '{sql}'"
            )

        if context is not None:
            # Secondary guard: detect explicit cross-tenant references
            try:
                TenantIsolationEnforcer.validate_no_cross_tenant_leak(sql, context)
            except TenantIsolationError as exc:
                raise ValueError(str(exc)) from exc

            # Primary isolation: wrap in tenant-scoped query
            scoped_sql, params = TenantIsolationEnforcer.scope_sql(sql, context)

            logger.debug(
                f"SQL execution | tenant={context.tenant_id} "
                f"user={context.user_id} params={params}"
            )
        else:
            logger.warning(
                "SQL query executed without RequestContext — "
                "tenant isolation NOT enforced. (Test/legacy path only.)"
            )
            scoped_sql = sql.strip().rstrip(";") + ";"
            params = []

        cursor = self.conn.cursor()

        # SQLite uses ? placeholders; params must be a list
        cursor.execute(scoped_sql, params)

        rows = cursor.fetchall()
        return [dict(row) for row in rows]

        rows = cursor.fetchall()
        return [dict(row) for row in rows]


# Singleton database service instance
supabase_service = SupabaseDatabaseService()
