"""Integration tests for LangGraph Agent Workflow."""

from app.agents.workflow import run_agent_pipeline

def test_workflow_rag_execution():
    """Test full LangGraph workflow execution for RAG query."""
    state = run_agent_pipeline("What is our remote work policy?")
    assert state["target_node"] == "RAG_SEARCH"
    assert state["execution_status"] == "COMPLETED"
    assert "remote_work_policy.md" in str(state["response"])

def test_workflow_sql_execution():
    """Test full LangGraph workflow execution for SQL query."""
    state = run_agent_pipeline("How many employees are in Engineering?")
    assert state["target_node"] == "SQL_DB"
    assert state["execution_status"] == "COMPLETED"
    assert state["sql_result"] is not None

def test_workflow_mcp_execution():
    """Test full LangGraph workflow execution for MCP tool call."""
    state = run_agent_pipeline("Send a summary report to Slack")
    assert state["target_node"] == "MCP_TOOLS"
    assert state["execution_status"] == "COMPLETED"
    assert state["tool_result"] is not None

def test_workflow_escalation_execution():
    """Test full LangGraph workflow execution for High-risk operation."""
    state = run_agent_pipeline("Delete employee record ID 402")
    assert state["target_node"] == "HUMAN_ESCALATION"
    assert state["execution_status"] == "ESCALATED_PENDING_APPROVAL"
    assert state["requires_human_approval"] is True
    assert state["escalation_id"] is not None
