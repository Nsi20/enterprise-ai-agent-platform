"""Structured trace event and Trace Engine for audit, evaluation, and observability."""

from __future__ import annotations
import time
import uuid
import json
from typing import Optional, Any, Dict, List
from datetime import datetime, timezone
from enum import Enum
from pydantic import BaseModel, Field


class NodeExecution(BaseModel):
    node_name: str
    started_at: float
    completed_at: Optional[float] = None
    latency_ms: Optional[float] = None
    success: bool = True
    error: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

    def complete(self, success: bool = True, error: Optional[str] = None) -> None:
        self.completed_at = time.monotonic()
        self.latency_ms = round((self.completed_at - self.started_at) * 1000, 2)
        self.success = success
        self.error = error


class SafetyDecision(BaseModel):
    triggered: bool
    rule: Optional[str] = None
    risk_level: Optional[str] = None
    reason: Optional[str] = None


class RouteDecision(BaseModel):
    target_node: str
    confidence: float
    reason: str
    risk_level: str
    requires_human_approval: bool
    method: str  # "RULE", "SEMANTIC", "LLM"


class TraceEvent(BaseModel):
    """Immutable record of a single pipeline execution — the canonical audit log unit."""

    trace_id: str = Field(default_factory=lambda: f"TRACE-{uuid.uuid4().hex[:8].upper()}")
    tenant_id: str
    user_id: str
    role: str
    query: str
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    # Pipeline decisions
    safety_decision: Optional[SafetyDecision] = None
    route_decision: Optional[RouteDecision] = None
    node_executions: List[NodeExecution] = Field(default_factory=list)

    # Final output
    final_response: Optional[str] = None
    escalated: bool = False
    escalation_reason: Optional[str] = None

    # Quality metrics
    evaluation_score: Optional[float] = None
    total_latency_ms: Optional[float] = None

    # Pipeline start time (monotonic, not serialised)
    _started_at: float = 0.0

    model_config = {"arbitrary_types_allowed": True}

    def __init__(self, **data: Any):
        super().__init__(**data)
        object.__setattr__(self, "_started_at", time.monotonic())

    def record_node(self, node_name: str) -> NodeExecution:
        execution = NodeExecution(node_name=node_name, started_at=time.monotonic())
        self.node_executions.append(execution)
        return execution

    def finalise(self, response: str) -> None:
        self.final_response = response
        started = object.__getattribute__(self, "_started_at")
        self.total_latency_ms = round((time.monotonic() - started) * 1000, 2)

    def to_audit_dict(self) -> Dict[str, Any]:
        """Return a serialisable dict suitable for Supabase audit log insertion."""
        return {
            "trace_id": self.trace_id,
            "tenant_id": self.tenant_id,
            "user_id": self.user_id,
            "role": self.role,
            "query": self.query,
            "created_at": self.created_at,
            "safety_triggered": self.safety_decision.triggered if self.safety_decision else False,
            "route_target": self.route_decision.target_node if self.route_decision else None,
            "route_confidence": self.route_decision.confidence if self.route_decision else None,
            "route_method": self.route_decision.method if self.route_decision else None,
            "escalated": self.escalated,
            "escalation_reason": self.escalation_reason,
            "evaluation_score": self.evaluation_score,
            "total_latency_ms": self.total_latency_ms,
            "node_executions": [e.model_dump() for e in self.node_executions],
            "final_response_preview": (self.final_response or "")[:500],
        }
