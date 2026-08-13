"""TenantMiddleware — request-level authentication and tenant context injection.

Position in the middleware stack
─────────────────────────────────
    FastAPI app
        │
        ▼
    CORSMiddleware      (registered second, runs second)
        │
        ▼
    TenantMiddleware    (registered first, runs first)
        │
        ▼
    Route Handler

Excluded paths
──────────────
The following paths bypass JWT validation (public):
    /health         — infrastructure health checks
    /docs           — Swagger UI
    /openapi.json   — OpenAPI schema
    /               — Static dashboard
    /static/*       — Static assets

All /api/v1/* routes require a valid Bearer token.

Flow for protected paths
─────────────────────────
    1. Extract Authorization: Bearer <token>
    2. Verify JWT with jwt_provider.decode_token()
    3. Build RequestContext from verified claims
    4. Enrich permissions from role (overrides JWT advisory claims)
    5. Store in TenantContext (contextvars)
    6. Forward to route handler
    7. Clear TenantContext after response (defense in depth)

Failure modes
─────────────
    Missing header  → 401 with WWW-Authenticate: Bearer
    Invalid token   → 401 with detail
    Expired token   → 401 with detail
"""

from __future__ import annotations

import json
from typing import Set

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response, JSONResponse
from starlette.types import ASGIApp

from app.auth.cognito import jwt_provider, AuthenticationError
from app.auth.rbac import RBACPolicy
from app.core.request_context import RequestContext
from app.tenancy.context import TenantContext
from app.core.logging import logger


# Paths that do not require authentication
_PUBLIC_PATHS: Set[str] = {
    "/",
    "/health",
    "/docs",
    "/redoc",
    "/openapi.json",
}

_PUBLIC_PREFIXES: tuple[str, ...] = ("/static",)


def _is_public(path: str) -> bool:
    if path in _PUBLIC_PATHS:
        return True
    return any(path.startswith(prefix) for prefix in _PUBLIC_PREFIXES)


class TenantMiddleware(BaseHTTPMiddleware):
    """Starlette middleware that enforces JWT authentication on all API routes."""

    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)

    async def dispatch(self, request: Request, call_next) -> Response:
        if _is_public(request.url.path):
            return await call_next(request)

        # ── Extract Bearer token ───────────────────────────────────────────────
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return JSONResponse(
                status_code=401,
                content={
                    "error": "Authentication required.",
                    "detail": "Provide a Bearer token in the Authorization header.",
                },
                headers={"WWW-Authenticate": "Bearer"},
            )

        token = auth_header[len("Bearer "):]

        # ── Verify JWT ────────────────────────────────────────────────────────
        try:
            claims = jwt_provider.decode_token(token)
        except AuthenticationError as exc:
            logger.warning(f"TenantMiddleware: JWT rejected | path={request.url.path} | {exc}")
            return JSONResponse(
                status_code=401,
                content={"error": "Invalid or expired token.", "detail": str(exc)},
                headers={"WWW-Authenticate": "Bearer"},
            )

        # ── Build and enrich RequestContext ───────────────────────────────────
        context = RequestContext.from_jwt_claims(claims)
        context = RBACPolicy.enrich_context_permissions(context)

        # ── Store in contextvars ──────────────────────────────────────────────
        token_ref = TenantContext.set(context)

        logger.info(
            f"TenantMiddleware: authenticated | trace={context.trace_id} "
            f"tenant={context.tenant_id} user={context.user_id} role={context.role} "
            f"path={request.url.path}"
        )

        try:
            response = await call_next(request)
        finally:
            # Clear context after response — defense in depth
            TenantContext.reset(token_ref)

        return response
