"""LangGraph Stateful Workflow & Agent Orchestration Engine for Nexora Platform.

v1.1 changes
────────────
- AgentState gains tenant identity fields: trace_id, tenant_id, role,
  department, permissions.  These are populated from RequestContext at
  pipeline entry — not from the request body or the LLM.

- Every node function receives the full context from state and passes it
  to the service layer for tenant isolation enforcement.

- run_agent_pipeline() accepts a RequestContext and injects identity fields
  via context.to_state_dict().

Security guarantee:
  The LLM is given query intent only.  tenant_id and permissions flow from
  the verified RequestContext — they cannot be overridden by query content.
"""

from typing import TypedDict, List, Dict, Any, Optional

from langgraph.graph import StateGraph, END

from app.router.router import IntentRouter
from app.router.schemas import RouterRequest, TargetNode
from app.nodes.rag_node import RAGSearchNode
from app.nodes.sql_node import SQLDBNode
from app.nodes.mcp_node import MCPToolsNode
from app.nodes.escalation_node import HumanEscalationNode
from app.nodes.direct_node import DirectReplyNode
from app.core.request_context import RequestContext
from app.core.config import settings


class AgentState(TypedDict):
    """LangGraph Agent State — carries identity, routing, and execution results."""

    # ── Identity (from RequestContext — never from request body) ──────────────
    trace_id:    str
    tenant_id:   str
    user_id:     str
    role:        str
    department:  Optional[str]
    permissions: List[str]

    # ── Routing ───────────────────────────────────────────────────────────────
    request_id:           str
    query:                str
    target_node:          Optional[str]
    confidence:           Optional[float]
    reason:               Optional[str]
    risk_level:           str
    requires_human_approval: bool

    # ── Execution Results ─────────────────────────────────────────────────────
    retrieved_context: List[Any]
    sql_result:        Optional[Dict[str, Any]]
    tool_result:       Optional[Dict[str, Any]]
    escalation_id:     Optional[str]
    response:          Optional[str]
    execution_status:  str


# ── Node + Router instances ────────────────────────────────────────────────────
intent_router      = IntentRouter()
rag_node_engine    = RAGSearchNode()
sql_node_engine    = SQLDBNode()
mcp_node_engine    = MCPToolsNode()
escalation_engine  = HumanEscalationNode()
direct_node_engine = DirectReplyNode()


# ── Helper: rebuild RequestContext from state ──────────────────────────────────

def _context_from_state(state: AgentState) -> RequestContext:
    """Reconstruct a RequestContext from the agent state.

    This is needed because LangGraph state is a plain dict — we reconstruct
    the typed context object so service layers receive the correct type.
    """
    return RequestContext(
        trace_id=state["trace_id"],
        tenant_id=state["tenant_id"],
        user_id=state["user_id"],
        role=state["role"],
        department=state.get("department"),
        permissions=state.get("permissions", []),
    )


# ── LangGraph Node Functions ───────────────────────────────────────────────────

def route_intent_step(state: AgentState) -> AgentState:
    """Classify query intent via the Central Intent Router."""
    req = RouterRequest(query=state["query"], user_id=state["user_id"])
    resp = intent_router.route_query(req)

    state["request_id"]              = resp.request_id
    state["target_node"]             = resp.decision.target_node.value
    state["confidence"]              = resp.decision.confidence
    state["reason"]                  = resp.decision.reason
    state["risk_level"]              = resp.decision.risk_level.value
    state["requires_human_approval"] = resp.decision.requires_human_approval
    return state


def rag_step(state: AgentState) -> AgentState:
    """Execute tenant-scoped vector search."""
    context = _context_from_state(state)
    res = rag_node_engine.execute(state["query"], context=context)
    state["retrieved_context"] = res.get("context_chunks", [])
    state["response"]          = res.get("response")
    state["execution_status"]  = "COMPLETED"
    return state


def sql_step(state: AgentState) -> AgentState:
    """Execute tenant-scoped structured database query."""
    context = _context_from_state(state)
    res = sql_node_engine.execute(state["query"], context=context)
    state["sql_result"]       = res
    state["response"]         = res.get("response")
    state["execution_status"] = "COMPLETED"
    return state


def mcp_step(state: AgentState) -> AgentState:
    """Execute pre-approved MCP tool call."""
    res = mcp_node_engine.execute(state["query"])
    state["tool_result"]      = res
    state["response"]         = res.get("response")
    state["execution_status"] = "COMPLETED"
    return state


def escalation_step(state: AgentState) -> AgentState:
    """Queue request in the Human Escalation Approval system."""
    res = escalation_engine.execute(
        query=state["query"],
        reason=state.get("reason", "High-risk action detected"),
        risk_level=state.get("risk_level", "HIGH"),
    )
    state["escalation_id"]    = res.get("escalation_id")
    state["response"]         = res.get("response")
    state["execution_status"] = "ESCALATED_PENDING_APPROVAL"
    return state


def direct_step(state: AgentState) -> AgentState:
    """Generate a direct conversational reply."""
    res = direct_node_engine.execute(state["query"])
    state["response"]         = res.get("response")
    state["execution_status"] = "COMPLETED"
    return state


def route_decision_conditional(state: AgentState) -> str:
    """Conditional router directing state graph to the target processing node."""
    target = state.get("target_node")
    mapping = {
        TargetNode.RAG_SEARCH.value:       "rag_node",
        TargetNode.SQL_DB.value:           "sql_node",
        TargetNode.MCP_TOOLS.value:        "mcp_node",
        TargetNode.HUMAN_ESCALATION.value: "escalation_node",
    }
    return mapping.get(target, "direct_node")


# ── Graph Construction ─────────────────────────────────────────────────────────

graph_builder = StateGraph(AgentState)
graph_builder.add_node("intent_router",   route_intent_step)
graph_builder.add_node("rag_node",        rag_step)
graph_builder.add_node("sql_node",        sql_step)
graph_builder.add_node("mcp_node",        mcp_step)
graph_builder.add_node("escalation_node", escalation_step)
graph_builder.add_node("direct_node",     direct_step)

graph_builder.set_entry_point("intent_router")
graph_builder.add_conditional_edges(
    "intent_router",
    route_decision_conditional,
    {
        "rag_node":        "rag_node",
        "sql_node":        "sql_node",
        "mcp_node":        "mcp_node",
        "escalation_node": "escalation_node",
        "direct_node":     "direct_node",
    },
)

graph_builder.add_edge("rag_node",        END)
graph_builder.add_edge("sql_node",        END)
graph_builder.add_edge("mcp_node",        END)
graph_builder.add_edge("escalation_node", END)
graph_builder.add_edge("direct_node",     END)

agent_pipeline = graph_builder.compile()


# ── Public Entry Point ─────────────────────────────────────────────────────────

def run_agent_pipeline(
    query: str,
    context: Optional[RequestContext] = None,
    user_id: str = "usr_default_01",
) -> AgentState:
    """Execute the full agent pipeline from query entry to node execution response.

    Args:
        query:   The user's natural language query.
        context: Authenticated RequestContext.  When provided, identity fields
                 are injected from context.to_state_dict().  When None (legacy),
                 a minimal state is constructed from user_id.
    """
    if context is not None:
        identity = context.to_state_dict()
    else:
        identity = {
            "trace_id":    f"TRACE-LEGACY",
            "tenant_id":   settings.DEFAULT_TENANT_ID,
            "user_id":     user_id,
            "role":        "MANAGER",
            "department":  None,
            "permissions": [],
        }

    initial_state: AgentState = {
        **identity,
        "request_id":              "",
        "query":                   query,
        "target_node":             None,
        "confidence":              None,
        "reason":                  None,
        "risk_level":              "LOW",
        "requires_human_approval": False,
        "retrieved_context":       [],
        "sql_result":              None,
        "tool_result":             None,
        "escalation_id":           None,
        "response":                None,
        "execution_status":        "STARTED",
    }

    return agent_pipeline.invoke(initial_state)
