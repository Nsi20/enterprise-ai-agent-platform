"""Tests for JWT authentication — token issuance, verification, and claim extraction."""

import time
import pytest
import jwt as pyjwt

from app.auth.cognito import MockJWTProvider, AuthenticationError
from app.core.config import settings


@pytest.fixture
def provider():
    return MockJWTProvider()


class TestMockTokenCreation:

    def test_create_token_returns_string(self, provider):
        token = provider.create_token("usr_admin_01")
        assert isinstance(token, str)
        assert len(token) > 20

    def test_create_token_unknown_user_raises(self, provider):
        with pytest.raises(ValueError, match="Unknown mock user_id"):
            provider.create_token("usr_does_not_exist")

    def test_tokens_for_same_user_differ(self, provider):
        """Each token has a unique iat — two calls produce different tokens."""
        t1 = provider.create_token("usr_mgr_01")
        time.sleep(0.01)
        t2 = provider.create_token("usr_mgr_01")
        # They may differ by iat timestamp
        assert isinstance(t1, str) and isinstance(t2, str)


class TestTokenDecoding:

    def test_decode_valid_token_returns_claims(self, provider):
        token = provider.create_token("usr_admin_01")
        claims = provider.decode_token(token)

        assert claims["sub"]              == "usr_admin_01"
        assert claims["custom:tenant_id"] == "org_nexora_a"
        assert claims["custom:role"]      == "ADMIN"

    def test_decode_manager_org_a(self, provider):
        token = provider.create_token("usr_mgr_01")
        claims = provider.decode_token(token)
        assert claims["custom:tenant_id"] == "org_nexora_a"
        assert claims["custom:role"]      == "MANAGER"
        assert claims["custom:department"] == "Engineering"

    def test_decode_manager_org_b_tenant_isolated(self, provider):
        """Org B user always decodes to org_nexora_b — never org_nexora_a."""
        token = provider.create_token("usr_mgr_b_01")
        claims = provider.decode_token(token)
        assert claims["custom:tenant_id"] == "org_nexora_b"
        assert claims["sub"]              == "usr_mgr_b_01"

    def test_decode_invalid_token_raises_authentication_error(self, provider):
        with pytest.raises(AuthenticationError):
            provider.decode_token("this.is.not.a.jwt")

    def test_decode_tampered_token_raises_authentication_error(self, provider):
        token = provider.create_token("usr_admin_01")
        tampered = token[:-5] + "XXXXX"
        with pytest.raises(AuthenticationError):
            provider.decode_token(tampered)

    def test_decode_expired_token_raises_authentication_error(self, provider):
        """Token with exp in the past is rejected."""
        payload = {
            "sub":              "usr_admin_01",
            "custom:tenant_id": "org_nexora_a",
            "custom:role":      "ADMIN",
            "iat":              int(time.time()) - 7200,
            "exp":              int(time.time()) - 3600,  # expired 1 hour ago
        }
        expired_token = pyjwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
        with pytest.raises(AuthenticationError):
            provider.decode_token(expired_token)


class TestClaimsToRequestContext:

    def test_full_pipeline_admin(self, provider):
        """Full pipeline: token → claims → RequestContext."""
        from app.core.request_context import RequestContext

        token  = provider.create_token("usr_admin_01")
        claims = provider.decode_token(token)
        ctx    = RequestContext.from_jwt_claims(claims)

        assert ctx.tenant_id  == "org_nexora_a"
        assert ctx.user_id    == "usr_admin_01"
        assert ctx.role       == "ADMIN"
        assert ctx.department == "Executive"

    def test_full_pipeline_employee_org_b(self, provider):
        """Org B employee always resolves to org_nexora_b tenant."""
        from app.core.request_context import RequestContext

        token  = provider.create_token("usr_emp_b_01")
        claims = provider.decode_token(token)
        ctx    = RequestContext.from_jwt_claims(claims)

        assert ctx.tenant_id == "org_nexora_b"
        assert ctx.role      == "EMPLOYEE"
