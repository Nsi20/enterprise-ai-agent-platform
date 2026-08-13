"""Model Context Protocol (MCP) Tool Schemas."""

from pydantic import BaseModel, Field
from typing import Dict, Any, Optional

class MCPToolDefinition(BaseModel):
    name: str = Field(..., description="Unique tool identifier")
    description: str = Field(..., description="Human-readable tool documentation")
    parameters: Dict[str, Any] = Field(..., description="JSON Schema parameter specifications")
    risk_level: str = Field(default="LOW", description="Risk level (LOW, MEDIUM, HIGH, CRITICAL)")
    pre_approved: bool = Field(default=True, description="Pre-approval authorization flag")

class MCPToolCallRequest(BaseModel):
    tool_name: str
    arguments: Dict[str, Any] = Field(default_factory=dict)
    caller_id: Optional[str] = Field(default="usr_default_01")

class MCPToolCallResponse(BaseModel):
    tool_name: str
    status: str  # "SUCCESS" or "FAILED"
    result: Dict[str, Any]
    execution_time_ms: float
