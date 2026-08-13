"""Unit tests for Central IntentRouter pipeline."""

from app.router.router import IntentRouter
from app.router.schemas import RouterRequest, TargetNode, RiskLevel

def test_intent_router_rag_search():
    """Test router accurately routes policy query to RAG_SEARCH."""
    router = IntentRouter()
    req = RouterRequest(query="What is our company's remote work policy?")
    res = router.route_query(req)
    assert res.decision.target_node == TargetNode.RAG_SEARCH
    assert res.decision.confidence >= 0.85
    assert res.decision.requires_human_approval is False

def test_intent_router_sql_db():
    """Test router accurately routes metrics query to SQL_DB."""
    router = IntentRouter()
    req = RouterRequest(query="How many employees are in the Engineering department?")
    res = router.route_query(req)
    assert res.decision.target_node == TargetNode.SQL_DB
    assert res.decision.confidence >= 0.85
    assert res.decision.requires_human_approval is False

def test_intent_router_mcp_tools():
    """Test router accurately routes pre-approved API status query to MCP_TOOLS."""
    router = IntentRouter()
    req = RouterRequest(query="Check the status of API endpoint payment-gateway")
    res = router.route_query(req)
    assert res.decision.target_node == TargetNode.MCP_TOOLS
    assert res.decision.requires_human_approval is False

def test_intent_router_human_escalation_delete():
    """Test router safety pre-check routes delete operation to HUMAN_ESCALATION."""
    router = IntentRouter()
    req = RouterRequest(query="Delete employee record ID 402")
    res = router.route_query(req)
    assert res.decision.target_node == TargetNode.HUMAN_ESCALATION
    assert res.decision.risk_level == RiskLevel.CRITICAL
    assert res.decision.requires_human_approval is True

def test_intent_router_human_escalation_money():
    """Test router safety pre-check routes financial transfer > $500 to HUMAN_ESCALATION."""
    router = IntentRouter()
    req = RouterRequest(query="Approve wire transfer of $1,200 to vendor")
    res = router.route_query(req)
    assert res.decision.target_node == TargetNode.HUMAN_ESCALATION
    assert res.decision.requires_human_approval is True

def test_intent_router_direct_reply():
    """Test router accurately routes greeting to DIRECT_REPLY."""
    router = IntentRouter()
    req = RouterRequest(query="Hello, good morning!")
    res = router.route_query(req)
    assert res.decision.target_node == TargetNode.DIRECT_REPLY
    assert res.decision.requires_human_approval is False
