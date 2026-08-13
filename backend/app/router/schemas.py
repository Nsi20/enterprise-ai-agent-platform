"""Pydantic Router Schemas and Contract Definitions for Nexora Platform."""

from enum import Enum
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field, field_validator

class TargetNode(str, Enum):
    """Supported target processing nodes in the enterprise agent architecture."""
    RAG_SEARCH = "RAG_SEARCH"
    SQL_DB = "SQL_DB"
    MCP_TOOLS = "MCP_TOOLS"
    HUMAN_ESCALATION = "HUMAN_ESCALATION"
    DIRECT_REPLY = "DIRECT_REPLY"

class RiskLevel(str, Enum):
    """Risk severity level assigned by safety engine / router."""
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"

class RouterDecision(BaseModel):
    """Locked Router Contract schema returned by central intent router."""
    target_node: TargetNode = Field(..., description="Target node for routing execution")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Classification confidence score between 0.0 and 1.0")
    reason: str = Field(..., description="Concise, professional summary explaining the routing decision")
    risk_level: RiskLevel = Field(default=RiskLevel.LOW, description="Assigned risk severity level")
    requires_human_approval: bool = Field(default=False, description="Flag indicating if human review is required before execution")

    @field_validator("confidence", mode="before")
    @classmethod
    def clamp_confidence(cls, v: Any) -> float:
        if isinstance(v, (int, float)):
            return round(max(0.0, min(1.0, float(v))), 4)
        return v

class RouterRequest(BaseModel):
    """User query payload submitted to API Gateway router."""
    query: str = Field(..., min_length=1, description="Incoming user query string")
    user_id: Optional[str] = Field(default="usr_default_01", description="ID of user submitting query")
    session_id: Optional[str] = Field(default="sess_default_01", description="Session identifier")
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Optional request context metadata")

class RouterResponse(BaseModel):
    """Complete API Gateway router response including decision metadata and execution latency."""
    request_id: str = Field(..., description="Unique UUID tracking identifier")
    query: str = Field(..., description="Original user query string")
    decision: RouterDecision = Field(..., description="Routing decision payload")
    execution_status: str = Field(default="ROUTED", description="Status of router processing")
    latency_ms: float = Field(..., description="Router processing time in milliseconds")
    timestamp: str = Field(..., description="ISO 8601 formatted timestamp")
