"""Standalone Model Context Protocol (MCP) Server for Nexora Enterprise."""

import time
from typing import Dict, Any, List
from mcp.tools import api_status, slack, ticketing
from mcp.schemas.tool_schemas import MCPToolDefinition, MCPToolCallRequest, MCPToolCallResponse

class MCPServer:
    """Standalone Model Context Protocol Tool Server."""

    def __init__(self):
        self.registry = {
            "check_api_status": (api_status.TOOL_DEFINITION, api_status.execute),
            "send_slack_message": (slack.TOOL_DEFINITION, slack.execute),
            "create_ticket": (ticketing.TOOL_DEFINITION, ticketing.execute)
        }

    def list_tools(self) -> List[Dict[str, Any]]:
        """Returns metadata definitions for all registered MCP tools."""
        return [defn for defn, _ in self.registry.values()]

    def call_tool(self, request: MCPToolCallRequest) -> MCPToolCallResponse:
        """Executes tool call request and returns structured response payload."""
        start_time = time.perf_counter()
        
        if request.tool_name not in self.registry:
            raise ValueError(f"MCP Tool '{request.tool_name}' is not registered.")

        defn, exec_fn = self.registry[request.tool_name]
        result = exec_fn(**request.arguments)
        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)

        return MCPToolCallResponse(
            tool_name=request.tool_name,
            status="SUCCESS",
            result=result,
            execution_time_ms=elapsed_ms
        )

mcp_server = MCPServer()
