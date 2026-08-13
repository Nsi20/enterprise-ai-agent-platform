"""MCP Tool: Check API Endpoint Status."""

from typing import Dict, Any

TOOL_DEFINITION = {
    "name": "check_api_status",
    "description": "Checks operational status, response latency, and uptime percentage of target API endpoint.",
    "parameters": {
        "type": "object",
        "properties": {
            "endpoint": {"type": "string", "description": "Target endpoint domain or service name"}
        },
        "required": ["endpoint"]
    },
    "risk_level": "LOW",
    "pre_approved": True
}

def execute(endpoint: str = "payment-gateway.nexora.internal") -> Dict[str, Any]:
    """Executes API status ping check."""
    return {
        "endpoint": endpoint,
        "status": "HEALTHY",
        "http_code": 200,
        "latency_ms": 24.8,
        "uptime_percentage": 99.99
    }
