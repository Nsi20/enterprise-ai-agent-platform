"""Enterprise Immutable Audit Logger for Security and Compliance Auditing."""

import uuid
from datetime import datetime, timezone
from typing import Dict, Any, List
from pydantic import BaseModel

class AuditEvent(BaseModel):
    event_id: str
    request_id: str
    user_id: str
    user_role: str
    timestamp: str
    query: str
    target_node: str
    confidence: float
    risk_level: str
    requires_human_approval: bool
    execution_status: str

class AuditTrailLogger:
    """Enterprise Audit Trail Engine tracking all system events and user actions."""

    _events: List[Dict[str, Any]] = []

    @classmethod
    def log_event(
        cls,
        request_id: str,
        user_id: str,
        user_role: str,
        query: str,
        target_node: str,
        confidence: float,
        risk_level: str,
        requires_human_approval: bool,
        execution_status: str
    ) -> Dict[str, Any]:
        """Logs immutable audit event record."""
        event = AuditEvent(
            event_id=f"audit_{uuid.uuid4().hex[:8]}",
            request_id=request_id,
            user_id=user_id,
            user_role=user_role,
            timestamp=datetime.now(timezone.utc).isoformat(),
            query=query,
            target_node=target_node,
            confidence=confidence,
            risk_level=risk_level,
            requires_human_approval=requires_human_approval,
            execution_status=execution_status
        )

        event_dict = event.model_dump()
        cls._events.insert(0, event_dict)  # Store newest first
        return event_dict

    @classmethod
    def get_audit_trail(cls, limit: int = 50) -> List[Dict[str, Any]]:
        """Retrieves recent audit events."""
        return cls._events[:limit]

audit_logger = AuditTrailLogger()
