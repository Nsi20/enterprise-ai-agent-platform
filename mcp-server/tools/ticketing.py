"""MCP Tool: Create Jira Ticket."""

from typing import Dict, Any

TOOL_DEFINITION = {
    "name": "create_ticket",
    "description": "Creates low-priority Jira/Linear ticket for issue tracking.",
    "parameters": {
        "type": "object",
        "properties": {
            "title": {"type": "string", "description": "Ticket summary title"},
            "priority": {"type": "string", "description": "Priority level (P1, P2, P3, P4)"}
        },
        "required": ["title"]
    },
    "risk_level": "LOW",
    "pre_approved": True
}

def execute(title: str = "Issue report", priority: str = "P3") -> Dict[str, Any]:
    """Executes ticket creation."""
    import uuid
    ticket_id = f"NEX-{uuid.uuid4().hex[:4].upper()}"
    return {
        "ticket_id": ticket_id,
        "title": title,
        "priority": priority,
        "status": "CREATED"
    }
