"""Unit tests for Deterministic Safety Engine."""

from app.router.safety import SafetyEngine
from app.router.schemas import TargetNode, RiskLevel

def test_delete_operation_triggers_escalation():
    """Test destructive delete operation triggers HUMAN_ESCALATION with CRITICAL risk."""
    decision = SafetyEngine.evaluate("Delete employee record ID 402")
    assert decision is not None
    assert decision.target_node == TargetNode.HUMAN_ESCALATION
    assert decision.risk_level == RiskLevel.CRITICAL
    assert decision.requires_human_approval is True
    assert "Destructive data operation" in decision.reason

def test_financial_transfer_over_threshold_triggers_escalation():
    """Test wire transfer > $500 triggers HUMAN_ESCALATION."""
    decision = SafetyEngine.evaluate("Approve wire transfer of $1,200 to supplier")
    assert decision is not None
    assert decision.target_node == TargetNode.HUMAN_ESCALATION
    assert decision.risk_level == RiskLevel.CRITICAL
    assert decision.requires_human_approval is True
    assert "$1,200.00" in decision.reason

def test_grant_admin_access_triggers_escalation():
    """Test privilege changes trigger HUMAN_ESCALATION."""
    decision = SafetyEngine.evaluate("Grant admin access to user 105")
    assert decision is not None
    assert decision.target_node == TargetNode.HUMAN_ESCALATION
    assert decision.risk_level == RiskLevel.HIGH
    assert decision.requires_human_approval is True

def test_user_frustration_triggers_escalation():
    """Test explicit manager request triggers HUMAN_ESCALATION."""
    decision = SafetyEngine.evaluate("I want to talk to a manager immediately")
    assert decision is not None
    assert decision.target_node == TargetNode.HUMAN_ESCALATION
    assert decision.requires_human_approval is True

def test_low_risk_query_passes_safety_check():
    """Test standard policy and metrics queries pass safety check without triggering."""
    assert SafetyEngine.evaluate("What is our remote work policy?") is None
    assert SafetyEngine.evaluate("How many employees are in Engineering?") is None
    assert SafetyEngine.evaluate("Send a summary report to Slack") is None
    assert SafetyEngine.evaluate("Check the status of API endpoint payment-gateway") is None
