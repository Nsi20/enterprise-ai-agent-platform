"""Direct Reply Node for Conversational Greetings and General Information."""

from typing import Dict, Any

class DirectReplyNode:
    """Conversational responder node for simple greetings and platform capability questions."""

    def execute(self, query: str) -> Dict[str, Any]:
        """Returns direct response without invoking external databases or tool schemas."""
        query_lower = query.lower()

        if "who are you" in query_lower or "what can you do" in query_lower:
            response_text = (
                "Hello! I am the **Nexora Enterprise AI Agent**, an autonomous control plane "
                "equipped with intelligent intent classification, safety guardrails, RAG document search, "
                "SQL database analytics, and Model Context Protocol (MCP) tool execution."
            )
        else:
            response_text = (
                "Hello! Welcome to Nexora Enterprise AI Platform. How can I assist you with company policy search, "
                "database metrics, or API operations today?"
            )

        return {
            "node": "DIRECT_REPLY",
            "query": query,
            "response": response_text,
            "tools_invoked": False
        }
