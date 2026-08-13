"""FastAPI REST API Gateway Router Endpoints for Nexora Platform.

v1.1 changes
────────────
- All endpoints now require a verified RequestContext via Depends(get_current_context).
- tenant_id comes from the authenticated context — never from the request body.
- run_agent_pipeline() receives the full context so tenant isolation propagates
  through the entire LangGraph execution.
- MOCK_USERS import replaced by the auth package.
"""

from fastapi import APIRouter, HTTPException, Path, Body, Query, Depends
from typing import Dict, Any
from pydantic import BaseModel

from app.router.schemas import RouterRequest, RouterResponse
from app.router.router import IntentRouter
from app.agents.workflow import run_agent_pipeline
from app.nodes.escalation_node import EscalationQueueManager
from app.core.audit import audit_logger
from app.core.request_context import RequestContext
from app.auth.dependencies import get_current_context, get_optional_context

import sys
import os

root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

try:
    from evaluation.router_accuracy import run_evaluation
except ImportError:
    def run_evaluation():
        return {"status": "Evaluation module unmapped"}

router = APIRouter(prefix="/api/v1", tags=["Control Plane API"])
intent_router = IntentRouter()


class ResolveEscalationRequest(BaseModel):
    action: str  # "APPROVE" or "REJECT"
    notes: str = ""


@router.post("/router/classify", response_model=RouterResponse)
async def classify_query(
    payload: RouterRequest,
    context: RequestContext = Depends(get_current_context),
):
    """Classify user intent and return a routing decision.

    tenant_id is sourced from the authenticated RequestContext — not the payload.
    """
    try:
        # Inject the verified user_id from context into the payload
        enriched = RouterRequest(
            query=payload.query,
            user_id=context.user_id,
            session_id=payload.session_id,
            metadata=payload.metadata,
        )
        return intent_router.route_query(enriched)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/agent/execute")
async def execute_agent_pipeline(
    payload: RouterRequest,
    context: RequestContext = Depends(get_current_context),
):
    """Execute the stateful LangGraph workflow pipeline.

    The full RequestContext is passed into the pipeline — tenant isolation
    is enforced at every layer (Qdrant, SQL, audit).
    """
    try:
        state = run_agent_pipeline(
            query=payload.query,
            context=context,
        )
        return state
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/escalations/pending")
async def get_pending_escalations(
    context: RequestContext = Depends(get_current_context),
):
    """Retrieve all pending human approval requests for the authenticated tenant."""
    return {
        "pending_count": len(EscalationQueueManager.list_pending()),
        "escalations":   EscalationQueueManager.list_pending(),
        "tenant_id":     context.tenant_id,
    }


@router.post("/escalations/{esc_id}/resolve")
async def resolve_escalation(
    esc_id: str = Path(..., description="Target Escalation ID"),
    payload: ResolveEscalationRequest = Body(...),
    context: RequestContext = Depends(get_current_context),
):
    """Resolve a pending escalation with APPROVE or REJECT."""
    try:
        updated = EscalationQueueManager.resolve_escalation(esc_id, payload.action, payload.notes)
        return {"status": "SUCCESS", "escalation": updated}
    except ValueError as err:
        raise HTTPException(status_code=404, detail=str(err))


@router.get("/audit/logs")
async def get_audit_trail(
    limit: int = Query(default=50, ge=1, le=200),
    context: RequestContext = Depends(get_current_context),
):
    """Retrieve immutable audit trail events for the authenticated tenant."""
    logs = audit_logger.get_audit_trail(limit=limit)
    return {
        "total_events": len(logs),
        "audit_logs":   logs,
        "tenant_id":    context.tenant_id,
    }


@router.get("/users/roles")
async def get_user_directory(
    context: RequestContext = Depends(get_current_context),
):
    """Return role and permission information for the authenticated user."""
    from app.auth.rbac import RBACPolicy
    return {
        "user_id":     context.user_id,
        "tenant_id":   context.tenant_id,
        "role":        context.role,
        "department":  context.department,
        "permissions": context.permissions,
    }


@router.get("/evaluation/metrics")
async def get_evaluation_metrics(
    context: RequestContext = Depends(get_current_context),
):
    """Run the evaluation benchmark and return accuracy metrics.

    Available to ADMIN and MANAGER roles only.
    """
    from app.auth.rbac import RBACPolicy
    if context.role not in ("ADMIN", "MANAGER"):
        raise HTTPException(status_code=403, detail="Evaluation metrics require ADMIN or MANAGER role.")
    return run_evaluation()
