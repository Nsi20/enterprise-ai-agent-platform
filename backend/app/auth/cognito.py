"""Cognito JWT Authentication — Mock-compatible, production-ready interface.

Architecture
────────────
In development (COGNITO_MOCK_MODE=True):
    MockJWTProvider signs and verifies tokens with a local HMAC-SHA256 secret.
    This lets the entire auth pipeline run locally without AWS credentials.

In production (COGNITO_MOCK_MODE=False):
    CognitoJWTProvider fetches the Cognito JWKS and verifies RS256 tokens.
    No code changes required — the same interface is used throughout.

Interface contract (both providers):
    decode_token(token: str) -> Dict[str, Any]   # Returns verified claims
    create_mock_token(...)   -> str               # MockJWTProvider only

Design note:
    The JWT standard claim 'sub' maps to user_id.
    Cognito custom attributes are prefixed 'custom:' — tenant_id, role,
    department, permissions — matching the RequestContext.from_jwt_claims() spec.
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional

import jwt
from jwt import PyJWTError

from app.core.config import settings
from app.core.logging import logger


# ── Abstract Provider Interface ────────────────────────────────────────────────

class JWTProvider(ABC):
    """Abstract JWT provider — both mock and Cognito implement this contract."""

    @abstractmethod
    def decode_token(self, token: str) -> Dict[str, Any]:
        """Verify and decode a JWT.  Raises AuthenticationError on failure."""
        ...


class AuthenticationError(Exception):
    """Raised when JWT verification fails."""
    pass


# ── Mock Provider (Development) ────────────────────────────────────────────────

class MockJWTProvider(JWTProvider):
    """HMAC-SHA256 JWT provider for local development.

    Tokens are signed with JWT_SECRET from settings.
    The claim structure is identical to what Cognito would issue so that
    switching to CognitoJWTProvider requires zero changes downstream.

    Pre-seeded mock identities
    ──────────────────────────
    tenant: org_nexora_a   (Nexora Corp tenant A)
    tenant: org_nexora_b   (Nexora Corp tenant B — used for cross-tenant tests)
    """

    # Mock user directory — same shape as Cognito user pool records.
    # Keys are 'sub' values (user_id), values are JWT claim payloads.
    MOCK_USERS: Dict[str, Dict[str, Any]] = {
        # ── Org A ──────────────────────────────────────────────────────────────
        "usr_admin_01": {
            "sub":                "usr_admin_01",
            "email":              "sarah@nexora-a.internal",
            "custom:tenant_id":   "org_nexora_a",
            "custom:role":        "ADMIN",
            "custom:department":  "Executive",
            "custom:permissions": "rag:read,sql:read,mcp:execute,escalation:create,admin:all",
        },
        "usr_mgr_01": {
            "sub":                "usr_mgr_01",
            "email":              "marcus@nexora-a.internal",
            "custom:tenant_id":   "org_nexora_a",
            "custom:role":        "MANAGER",
            "custom:department":  "Engineering",
            "custom:permissions": "rag:read,sql:read,mcp:execute,escalation:create",
        },
        "usr_analyst_01": {
            "sub":                "usr_analyst_01",
            "email":              "elena@nexora-a.internal",
            "custom:tenant_id":   "org_nexora_a",
            "custom:role":        "ANALYST",
            "custom:department":  "Finance",
            "custom:permissions": "rag:read,sql:read",
        },
        "usr_emp_01": {
            "sub":                "usr_emp_01",
            "email":              "david@nexora-a.internal",
            "custom:tenant_id":   "org_nexora_a",
            "custom:role":        "EMPLOYEE",
            "custom:department":  "Engineering",
            "custom:permissions": "rag:read",
        },
        # ── Org B — separate tenant (cross-tenant isolation tests) ─────────────
        "usr_mgr_b_01": {
            "sub":                "usr_mgr_b_01",
            "email":              "alex@nexora-b.internal",
            "custom:tenant_id":   "org_nexora_b",
            "custom:role":        "MANAGER",
            "custom:department":  "Operations",
            "custom:permissions": "rag:read,sql:read,mcp:execute,escalation:create",
        },
        "usr_emp_b_01": {
            "sub":                "usr_emp_b_01",
            "email":              "priya@nexora-b.internal",
            "custom:tenant_id":   "org_nexora_b",
            "custom:role":        "EMPLOYEE",
            "custom:department":  "Support",
            "custom:permissions": "rag:read",
        },
        # ── Demo / default ─────────────────────────────────────────────────────
        "usr_default_01": {
            "sub":                "usr_default_01",
            "email":              "demo@nexora.internal",
            "custom:tenant_id":   settings.DEFAULT_TENANT_ID,
            "custom:role":        "MANAGER",
            "custom:department":  "Engineering",
            "custom:permissions": "rag:read,sql:read,mcp:execute,escalation:create",
        },
    }

    def create_token(
        self,
        user_id: str,
        extra_claims: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Issue a signed mock JWT for the given user_id.

        Raises ValueError if user_id is not in MOCK_USERS.
        Use in tests and local development only.
        """
        base = self.MOCK_USERS.get(user_id)
        if base is None:
            raise ValueError(f"Unknown mock user_id: '{user_id}'")

        payload = dict(base)
        payload["iat"] = int(time.time())
        payload["exp"] = int(time.time()) + settings.JWT_EXPIRY_SECONDS
        payload["iss"] = f"https://cognito-idp.{settings.COGNITO_REGION}.amazonaws.com/{settings.COGNITO_USER_POOL_ID}"
        payload["aud"] = settings.COGNITO_APP_CLIENT_ID

        if extra_claims:
            payload.update(extra_claims)

        return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)

    def decode_token(self, token: str) -> Dict[str, Any]:
        """Verify and decode a mock JWT.  Raises AuthenticationError on failure."""
        try:
            claims = jwt.decode(
                token,
                settings.JWT_SECRET,
                algorithms=[settings.JWT_ALGORITHM],
                options={"verify_aud": False},   # audience check relaxed for local dev
            )
            logger.debug(f"Mock JWT verified: sub={claims.get('sub')} tenant={claims.get('custom:tenant_id')}")
            return claims
        except PyJWTError as exc:
            raise AuthenticationError(f"JWT verification failed: {exc}") from exc


# ── Cognito Provider (Production) ──────────────────────────────────────────────

class CognitoJWTProvider(JWTProvider):
    """RS256 JWT verification against the Cognito JWKS endpoint.

    Activated automatically when COGNITO_MOCK_MODE=False in settings.
    Fetches the public key set once at startup and caches it.
    """

    def __init__(self) -> None:
        import requests
        from jwt import PyJWKClient

        jwks_url = (
            f"https://cognito-idp.{settings.COGNITO_REGION}.amazonaws.com"
            f"/{settings.COGNITO_USER_POOL_ID}/.well-known/jwks.json"
        )
        logger.info(f"Fetching Cognito JWKS from: {jwks_url}")
        self._jwks_client = PyJWKClient(jwks_url)

    def decode_token(self, token: str) -> Dict[str, Any]:
        """Verify and decode a Cognito-issued RS256 JWT."""
        try:
            from jwt import PyJWKClient
            signing_key = self._jwks_client.get_signing_key_from_jwt(token)
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],
                audience=settings.COGNITO_APP_CLIENT_ID,
            )
            logger.debug(f"Cognito JWT verified: sub={claims.get('sub')} tenant={claims.get('custom:tenant_id')}")
            return claims
        except PyJWTError as exc:
            raise AuthenticationError(f"Cognito JWT verification failed: {exc}") from exc


# ── Active Provider Selection ──────────────────────────────────────────────────

def _build_provider() -> JWTProvider:
    if settings.COGNITO_MOCK_MODE:
        logger.info("JWT provider: MockJWTProvider (COGNITO_MOCK_MODE=True)")
        return MockJWTProvider()
    else:
        logger.info("JWT provider: CognitoJWTProvider (COGNITO_MOCK_MODE=False)")
        return CognitoJWTProvider()


# Singleton — imported and used by auth/dependencies.py and tests.
jwt_provider: JWTProvider = _build_provider()
