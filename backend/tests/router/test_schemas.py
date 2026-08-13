"""Unit tests for Pydantic Router Schemas."""

import pytest
from app.router.schemas import TargetNode, RiskLevel, RouterDecision, RouterRequest, RouterResponse

def test_router_decision_schema_valid():
    """Test valid RouterDecision instantiation."""
    decision = RouterDecision(
        target_node=TargetNode.RAG_SEARCH,
        confidence=0.974,
        reason="Query requires internal policy search.",
        risk_level=RiskLevel.LOW,
        requires_human_approval=False
    )
    assert decision.target_node == TargetNode.RAG_SEARCH
    assert decision.confidence == 0.974
    assert decision.requires_human_approval is False

def test_router_decision_confidence_clamping():
    """Test confidence score rounding and clamping behavior."""
    decision = RouterDecision(
        target_node=TargetNode.HUMAN_ESCALATION,
        confidence=1.05,
        reason="Destructive operation detected.",
        risk_level=RiskLevel.CRITICAL,
        requires_human_approval=True
    )
    assert decision.confidence == 1.0

def test_router_request_default_metadata():
    """Test RouterRequest default fields."""
    req = RouterRequest(query="What is our remote work policy?")
    assert req.query == "What is our remote work policy?"
    assert req.user_id == "usr_default_01"
