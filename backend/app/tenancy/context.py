"""TenantContext — contextvars store for RequestContext propagation.

Problem solved
──────────────
Once the middleware builds a RequestContext, every downstream function needs
access to it.  Threading it explicitly through every function signature works
but is fragile — a single missed parameter bypasses tenant isolation silently.

Solution: store the context in a Python contextvars.ContextVar.  Each async
request gets its own context variable — there is no cross-request leakage.
Downstream services call TenantContext.get() to retrieve the context without
needing an explicit parameter.

Usage
─────
    # In middleware / auth dependency (set once per request):
    TenantContext.set(context)

    # In any downstream service or node (read-only):
    ctx = TenantContext.get()   # raises TenantContextError if not set
    ctx = TenantContext.get_or_none()  # returns None if not set
"""

from __future__ import annotations

import contextvars
from typing import Optional

from app.core.request_context import RequestContext


class TenantContextError(RuntimeError):
    """Raised when TenantContext.get() is called before the context was set."""
    pass


_tenant_context_var: contextvars.ContextVar[Optional[RequestContext]] = (
    contextvars.ContextVar("tenant_context", default=None)
)


class TenantContext:
    """Thread-safe, async-safe RequestContext store using Python contextvars."""

    @staticmethod
    def set(context: RequestContext) -> contextvars.Token:
        """Store the context for the current async task.
        Returns a token that can be used to restore the previous value."""
        return _tenant_context_var.set(context)

    @staticmethod
    def get() -> RequestContext:
        """Retrieve the current RequestContext.  Raises TenantContextError if unset.

        This should never be None in a properly authenticated request.
        If it raises, it means a code path executed outside the auth boundary.
        """
        ctx = _tenant_context_var.get()
        if ctx is None:
            raise TenantContextError(
                "TenantContext accessed before authentication. "
                "Ensure all routes use Depends(get_current_context)."
            )
        return ctx

    @staticmethod
    def get_or_none() -> Optional[RequestContext]:
        """Retrieve the current context or None (safe for optional auth paths)."""
        return _tenant_context_var.get()

    @staticmethod
    def reset(token: contextvars.Token) -> None:
        """Restore the previous context value using a token from set()."""
        _tenant_context_var.reset(token)

    @staticmethod
    def clear() -> None:
        """Clear the context (used in test teardown)."""
        _tenant_context_var.set(None)
