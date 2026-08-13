"""Shared Pytest fixtures for Nexora Platform tests."""

import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.auth.cognito import MockJWTProvider

provider = MockJWTProvider()

@pytest.fixture
def client():
    """FastAPI TestClient fixture authenticated as default manager user."""
    token = provider.create_token("usr_mgr_01")
    with TestClient(app) as c:
        c.headers.update({"Authorization": f"Bearer {token}"})
        yield c

@pytest.fixture
def unauthenticated_client():
    """FastAPI TestClient fixture with no auth header."""
    with TestClient(app) as c:
        yield c
