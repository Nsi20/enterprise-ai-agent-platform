"""Basic health check test for FastAPI gateway."""

def test_health_check(client):
    """Verifies /health endpoint returns HTTP 200 OK and online status."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "online"
    assert "platform" in data
