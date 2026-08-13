"""Unit tests for Node Processing Engines (RAG, SQL, MCP, Escalation, Direct Reply)."""

from app.nodes.rag_node import RAGSearchNode
from app.nodes.sql_node import SQLDBNode
from app.nodes.mcp_node import MCPToolsNode
from app.nodes.escalation_node import HumanEscalationNode, EscalationQueueManager
from app.nodes.direct_node import DirectReplyNode

def test_rag_node_execution():
    """Test RAGSearchNode returns citations and context chunks."""
    node = RAGSearchNode()
    result = node.execute("What is our remote work policy?")
    assert result["node"] == "RAG_SEARCH"
    assert result["retrieved_docs_count"] > 0
    assert "remote_work_policy.md" in result["citations"]
    assert len(result["response"]) > 20

def test_sql_node_execution():
    """Test SQLDBNode validates query and returns tabular rows."""
    node = SQLDBNode()
    result = node.execute("How many employees are in Engineering?")
    assert result["node"] == "SQL_DB"
    assert result["record_count"] >= 3
    assert result["validated_read_only"] is True

def test_mcp_node_execution():
    """Test MCPToolsNode executes pre-approved Slack tool."""
    node = MCPToolsNode()
    result = node.execute("Send a summary report to Slack")
    assert result["node"] == "MCP_TOOLS"
    assert result["tool_name"] == "send_slack_message"
    assert result["execution_status"] == "SUCCESS"

def test_escalation_node_execution():
    """Test HumanEscalationNode creates pending review item."""
    node = HumanEscalationNode()
    result = node.execute("Delete employee 402", reason="Destructive operation", risk_level="CRITICAL")
    assert result["node"] == "HUMAN_ESCALATION"
    assert result["requires_human_approval"] is True
    assert result["status"] == "PENDING_REVIEW"
    
    # Verify item exists in EscalationQueueManager
    pending = EscalationQueueManager.list_pending()
    assert len(pending) > 0
    esc_id = result["escalation_id"]
    
    # Verify resolution action
    resolved = EscalationQueueManager.resolve_escalation(esc_id, "APPROVE", "Security officer authorized")
    assert resolved["status"] == "APPROVED"

def test_direct_node_execution():
    """Test DirectReplyNode returns greeting response."""
    node = DirectReplyNode()
    result = node.execute("Hello, who are you?")
    assert result["node"] == "DIRECT_REPLY"
    assert "Nexora Enterprise AI Agent" in result["response"]
