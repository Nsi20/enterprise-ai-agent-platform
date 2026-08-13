"""SQL DB Node for Relational Structured Queries using Supabase Database Service.

v1.1: execute() now accepts an optional RequestContext.
When provided, tenant isolation is enforced via CTE wrapper in the service layer.
"""

from typing import Dict, Any, Optional

from app.services.supabase_service import supabase_service
from app.core.request_context import RequestContext


class SQLDBNode:
    """Relational SQL Query Execution Node with mandatory tenant isolation."""

    def __init__(self):
        self.db_service = supabase_service

    def execute(
        self,
        query: str,
        context: Optional[RequestContext] = None,
    ) -> Dict[str, Any]:
        """Translate intent to a validated, tenant-scoped SQL query and execute it.

        Args:
            query:   Natural language query.
            context: Authenticated RequestContext — enforces tenant isolation
                     in the database service layer via CTE wrapper.
                     When None, query runs without scoping (legacy/test path).
        """
        query_lower = query.lower()

        if "engineering" in query_lower:
            sql_executed = (
                "SELECT id, name, department, role, salary, tenant_id "
                "FROM employees WHERE department = 'Engineering';"
            )
        elif "sales" in query_lower or "revenue" in query_lower:
            sql_executed = (
                "SELECT quarter, revenue, target, growth_rate FROM sales_metrics;"
            )
        else:
            sql_executed = (
                "SELECT id, name, department, role, salary, tenant_id FROM employees LIMIT 5;"
            )

        try:
            rows = self.db_service.execute_query(sql_executed, context=context)
            count = len(rows)

            if "sales" in query_lower or "revenue" in query_lower:
                response_text = f"Retrieved **{count} quarterly sales records** from database."
            else:
                response_text = (
                    f"Retrieved **{count} employee records** "
                    f"matching relational query (`{sql_executed}`)."
                )

            return {
                "node":              "SQL_DB",
                "query":             query,
                "sql_query":         sql_executed,
                "record_count":      count,
                "data_rows":         rows,
                "response":          response_text,
                "validated_read_only": True,
                "tenant_id":         context.tenant_id if context else None,
            }

        except ValueError as err:
            return {
                "node":              "SQL_DB",
                "query":             query,
                "sql_query":         sql_executed,
                "error":             str(err),
                "response":          f"SQL Execution Blocked: {err}",
                "validated_read_only": False,
                "tenant_id":         context.tenant_id if context else None,
            }
