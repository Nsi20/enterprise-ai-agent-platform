"""FastAPI dependency injection bridge — authentication gate for all API endpoints.

Usage
─────
    from app.auth.dependencies import get_current_context

    @router.post("/agent/execute")
    async def execute(
        payload: RouterRequest,
        context: RequestContext = Depends(get_current_context),
    ):
        ...

Flow
────
    Authorization: Bearer <token>
           │
           ▼
    jwt_provider.decode_token()     # Verifies signature, expiry, issuer
           │
           ▼
    RequestContext.from_jwt_claims()  # Builds immutable identity object
           │
           ▼
    RBACPolicy.enrich_context_permissions()  # Role → canonical permissions
           │
           ▼
    TenantContext.set(context)       # Stores in contextvars for downstream
           │
           ▼
    returns RequestContext

Error responses
───────────────
    401 Unauthorized — missing or invalid token
    403 Forbidden    — token valid but tenant/role lacks access (raised per-endpoint)
"""

from __future__ import annotations

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth.cognito import jwt_provider, AuthenticationError
from app.auth.rbac import RBACPolicy
from app.core.request_context import RequestContext
from app.core.logging import logger

# Re-exported for convenience so endpoints only need one import
__all__ = ["get_current_context", "get_optional_context"]

_bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> RequestContext:
    """FastAPI dependency: verifies the JWT and returns an authoritative RequestContext.

    This is the single mandatory authentication gate.  Every protected endpoint
    must declare:  context: RequestContext = Depends(get_current_context)

    In COGNITO_MOCK_MODE, the header is:
        Authorization: Bearer <token_from_MockJWTProvider.create_token()>
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Provide a Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        claims = jwt_provider.decode_token(credentials.credentials)
    except AuthenticationError as exc:
        logger.warning(f"JWT authentication failed: {exc}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired token: {exc}",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    # Build immutable context from verified claims
    context = RequestContext.from_jwt_claims(claims)

    # Re-derive permissions from role — JWT claims are advisory only
    context = RBACPolicy.enrich_context_permissions(context)

    # Store in contextvars so downstream layers can retrieve without arg threading
    from app.tenancy.context import TenantContext
    TenantContext.set(context)

    logger.info(
        f"Authenticated | trace={context.trace_id} "
        f"tenant={context.tenant_id} user={context.user_id} role={context.role}"
    )

    return context


async def get_optional_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> RequestContext | None:
    """Optional auth dependency — returns None instead of 401 if no token present.

    Use for public endpoints or health checks where auth is informational.
    Do NOT use for any endpoint that touches tenant data.
    """
    if credentials is None:
        return None
    try:
        return await get_current_context(credentials)
    except HTTPException:
        return None
