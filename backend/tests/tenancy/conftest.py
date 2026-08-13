"""Shared fixtures for tenancy test suite."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.auth.cognito import MockJWTProvider
from app.core.request_context import RequestContext
from app.auth.rbac import RBACPolicy
from app.tenancy.context import TenantContext


# ── JWT Token Factory ──────────────────────────────────────────────────────────

_provider = MockJWTProvider()


def make_token(user_id: str) -> str:
    """Issue a signed mock JWT for the given user_id."""
    return _provider.create_token(user_id)


def make_auth_header(user_id: str) -> dict:
    """Return an Authorization header dict for the given user_id."""
    return {"Authorization": f"Bearer {make_token(user_id)}"}


# ── RequestContext Fixtures ────────────────────────────────────────────────────

@pytest.fixture
def ctx_admin_org_a() -> RequestContext:
    """ADMIN context for org_nexora_a."""
    claims = _provider.MOCK_USERS["usr_admin_01"]
    ctx = RequestContext.from_jwt_claims(claims)
    return RBACPolicy.enrich_context_permissions(ctx)


@pytest.fixture
def ctx_manager_org_a() -> RequestContext:
    """MANAGER context for org_nexora_a."""
    claims = _provider.MOCK_USERS["usr_mgr_01"]
    ctx = RequestContext.from_jwt_claims(claims)
    return RBACPolicy.enrich_context_permissions(ctx)


@pytest.fixture
def ctx_analyst_org_a() -> RequestContext:
    """ANALYST context for org_nexora_a."""
    claims = _provider.MOCK_USERS["usr_analyst_01"]
    ctx = RequestContext.from_jwt_claims(claims)
    return RBACPolicy.enrich_context_permissions(ctx)


@pytest.fixture
def ctx_employee_org_a() -> RequestContext:
    """EMPLOYEE context for org_nexora_a."""
    claims = _provider.MOCK_USERS["usr_emp_01"]
    ctx = RequestContext.from_jwt_claims(claims)
    return RBACPolicy.enrich_context_permissions(ctx)


@pytest.fixture
def ctx_manager_org_b() -> RequestContext:
    """MANAGER context for org_nexora_b (separate tenant)."""
    claims = _provider.MOCK_USERS["usr_mgr_b_01"]
    ctx = RequestContext.from_jwt_claims(claims)
    return RBACPolicy.enrich_context_permissions(ctx)


@pytest.fixture
def ctx_employee_org_b() -> RequestContext:
    """EMPLOYEE context for org_nexora_b (separate tenant)."""
    claims = _provider.MOCK_USERS["usr_emp_b_01"]
    ctx = RequestContext.from_jwt_claims(claims)
    return RBACPolicy.enrich_context_permissions(ctx)


# ── API Client Fixtures ────────────────────────────────────────────────────────

@pytest.fixture
def client():
    """Unauthenticated FastAPI TestClient."""
    with TestClient(app, raise_server_exceptions=True) as c:
        yield c


@pytest.fixture
def client_admin_org_a():
    """TestClient authenticated as org_nexora_a ADMIN."""
    with TestClient(app, raise_server_exceptions=True) as c:
        c.headers.update(make_auth_header("usr_admin_01"))
        yield c


@pytest.fixture
def client_manager_org_a():
    """TestClient authenticated as org_nexora_a MANAGER."""
    with TestClient(app, raise_server_exceptions=True) as c:
        c.headers.update(make_auth_header("usr_mgr_01"))
        yield c


@pytest.fixture
def client_employee_org_a():
    """TestClient authenticated as org_nexora_a EMPLOYEE."""
    with TestClient(app, raise_server_exceptions=True) as c:
        c.headers.update(make_auth_header("usr_emp_01"))
        yield c


@pytest.fixture
def client_manager_org_b():
    """TestClient authenticated as org_nexora_b MANAGER."""
    with TestClient(app, raise_server_exceptions=True) as c:
        c.headers.update(make_auth_header("usr_mgr_b_01"))
        yield c


@pytest.fixture(autouse=True)
def clear_tenant_context():
    """Clear TenantContext after every test to prevent state leakage."""
    yield
    TenantContext.clear()
