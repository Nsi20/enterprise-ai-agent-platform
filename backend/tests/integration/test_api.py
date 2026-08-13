"""Integration tests for API Gateway REST Endpoints."""

def test_api_unauthenticated_request_rejected(unauthenticated_client):
    """Test that requests without Bearer token are rejected with 401."""
    response = unauthenticated_client.post("/api/v1/router/classify", json={"query": "What is our remote work policy?"})
    assert response.status_code == 401
    assert "Authentication required" in response.json()["error"]

def test_api_classify_endpoint(client):
    """Test POST /api/v1/router/classify endpoint."""
    response = client.post("/api/v1/router/classify", json={"query": "What is our remote work policy?"})
    assert response.status_code == 200
    data = response.json()
    assert data["decision"]["target_node"] == "RAG_SEARCH"

def test_api_execute_endpoint(client):
    """Test POST /api/v1/agent/execute endpoint."""
    response = client.post("/api/v1/agent/execute", json={"query": "How many employees are in Engineering?"})
    assert response.status_code == 200
    data = response.json()
    assert data["target_node"] == "SQL_DB"
    assert data["execution_status"] == "COMPLETED"

def test_api_escalations_and_resolution(client):
    """Test escalation queue listing and approval endpoint."""
    # Trigger an escalation
    exec_res = client.post("/api/v1/agent/execute", json={"query": "Delete employee record ID 402"})
    assert exec_res.status_code == 200
    esc_id = exec_res.json()["escalation_id"]

    # Check pending list
    list_res = client.get("/api/v1/escalations/pending")
    assert list_res.status_code == 200
    assert list_res.json()["pending_count"] > 0

    # Resolve escalation
    resolve_res = client.post(f"/api/v1/escalations/{esc_id}/resolve", json={"action": "APPROVE", "notes": "Approved by SecOps"})
    assert resolve_res.status_code == 200
    assert resolve_res.json()["escalation"]["status"] == "APPROVED"
