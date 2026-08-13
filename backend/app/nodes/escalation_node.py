"""Human Escalation Approval Queue Node for High-Risk Enterprise Governance."""

import uuid
from datetime import datetime, timezone
from typing import Dict, Any, List

class EscalationQueueManager:
    """Manages pending human approval queue for high-risk operations."""
    
    _queue: List[Dict[str, Any]] = []

    @classmethod
    def create_escalation(cls, query: str, reason: str, risk_level: str) -> Dict[str, Any]:
        """Creates persistent escalation ticket in human approval queue."""
        esc_id = f"esc_{uuid.uuid4().hex[:8]}"
        timestamp = datetime.now(timezone.utc).isoformat()

        record = {
            "escalation_id": esc_id,
            "query": query,
            "reason": reason,
            "risk_level": risk_level,
            "status": "PENDING_REVIEW",
            "created_at": timestamp,
            "reviewer_notes": None,
            "action_taken": None
        }

        cls._queue.append(record)
        return record

    @classmethod
    def list_pending(cls) -> List[Dict[str, Any]]:
        """Returns all pending human escalation records."""
        return [r for r in cls._queue if r["status"] == "PENDING_REVIEW"]

    @classmethod
    def resolve_escalation(cls, esc_id: str, action: str, reviewer_notes: str = "") -> Dict[str, Any]:
        """Approve or Reject pending escalation item."""
        for record in cls._queue:
            if record["escalation_id"] == esc_id:
                record["status"] = "APPROVED" if action.upper() == "APPROVE" else "REJECTED"
                record["action_taken"] = action.upper()
                record["reviewer_notes"] = reviewer_notes
                record["resolved_at"] = datetime.now(timezone.utc).isoformat()
                return record
        raise ValueError(f"Escalation ID {esc_id} not found.")

class HumanEscalationNode:
    """Human Escalation Node handling dangerous actions and financial approvals."""

    def execute(self, query: str, reason: str = "High-risk action detected", risk_level: str = "HIGH") -> Dict[str, Any]:
        """Queues request in human approval workflow and generates alert response."""
        record = EscalationQueueManager.create_escalation(query, reason, risk_level)

        response_text = (
            f"🚨 **HIGH-RISK GOVERNANCE ALERT**: The operation requested (`{query}`) "
            f"has been flagged as **{risk_level}** risk. "
            f"The execution has been paused and submitted to the **Human Approval Queue** "
            f"(Escalation ID: `{record['escalation_id']}`).\n\n"
            f"**Reason**: {reason}\n"
            f"**Action Required**: Authorized Security Officer or System Administrator review."
        )

        return {
            "node": "HUMAN_ESCALATION",
            "query": query,
            "escalation_id": record["escalation_id"],
            "risk_level": risk_level,
            "requires_human_approval": True,
            "status": "PENDING_REVIEW",
            "escalation_record": record,
            "response": response_text
        }
