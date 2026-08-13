"""LLM Router Adapter for Probabilistic Intent Classification via EURI / OpenAI Gateway."""

import json
from typing import Optional
from openai import OpenAI, APIError
from app.router.schemas import RouterDecision, TargetNode, RiskLevel
from app.core.config import settings
from app.core.logging import logger

ROUTER_SYSTEM_PROMPT = """\
You are the Central Intent Classifier for an Enterprise AI Agent Platform.
Your sole responsibility is to analyze incoming user queries and route them to the correct specialized processing node.

### ROUTING TARGETS & RULES:
1. "RAG_SEARCH":
   - Use when the query asks about internal policies, company documentation, uploaded PDFs/text, remote work guidelines, or standard operating procedures.
   - Example: "What is our company's remote work policy?"

2. "SQL_DB":
   - Use when the query requires searching structured relational data such as employee metrics, sales data, customer databases, or numerical counts.
   - Example: "How many employees are in the Engineering department?"

3. "MCP_TOOLS":
   - Use when the query requires executing external actions, calling third-party APIs, sending emails, checking service health, or triggering external microservices via tools.
   - Example: "Check the status of API endpoint X or send a summary report to Slack."

4. "HUMAN_ESCALATION":
   - Use when the query contains high-risk actions (e.g., deleting data, approving money transfers > $500, access permissions changes) OR expresses high frustration requiring human agent intervention.
   - Example: "Delete employee record ID 402", "Transfer $1,200 to supplier", or "I want to talk to a manager immediately."

5. "DIRECT_REPLY":
   - Use ONLY for simple conversational greetings, small talk, or requests that require no internal data or external tools.
   - Example: "Hello", "How are you?", "What can you do?"

### CRITICAL CONSTRAINTS:
- You MUST return a JSON object with the following fields:
  - "target_node": One of ["RAG_SEARCH", "SQL_DB", "MCP_TOOLS", "HUMAN_ESCALATION", "DIRECT_REPLY"]
  - "confidence": Float between 0.00 and 1.00 indicating confidence level
  - "reason": Concise, professional summary of why this route was selected
  - "risk_level": One of ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
  - "requires_human_approval": Boolean flag (true for write/delete/financial > $500/access permission changes)

- Do NOT attempt to answer the question yourself when routing to RAG_SEARCH, SQL_DB, MCP_TOOLS, or HUMAN_ESCALATION.
- Safety Guardrail: Any write, delete, financial transaction > $500, or admin privilege change MUST be assigned target_node "HUMAN_ESCALATION", risk_level "CRITICAL" or "HIGH", and requires_human_approval true.
"""

class LLMRouterAdapter:
    """Invokes LLM API Gateway for complex or ambiguous query routing decisions."""

    def __init__(self):
        self.api_key = settings.OPENAI_API_KEY
        self.base_url = settings.OPENAI_API_BASE
        self.model = settings.ROUTER_LLM_MODEL

    def route(self, query: str) -> RouterDecision:
        """Evaluates query via LLM intent classifier."""
        # Fallback if API key is not configured or in offline test mode
        if not self.api_key or self.api_key == "mock-key":
            logger.info("Using heuristic LLM adapter fallback (no live API key provided).")
            return self._heuristic_fallback(query)

        try:
            client = OpenAI(api_key=self.api_key, base_url=self.base_url)
            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": ROUTER_SYSTEM_PROMPT},
                    {"role": "user", "content": query}
                ],
                response_format={"type": "json_object"},
                temperature=0.0
            )

            content = response.choices[0].message.content
            data = json.loads(content)
            
            return RouterDecision(
                target_node=TargetNode(data.get("target_node", "RAG_SEARCH")),
                confidence=float(data.get("confidence", 0.88)),
                reason=str(data.get("reason", "LLM intent classification decision.")),
                risk_level=RiskLevel(data.get("risk_level", "LOW")),
                requires_human_approval=bool(data.get("requires_human_approval", False))
            )

        except (APIError, Exception) as err:
            logger.warning(f"LLM router adapter fallback triggered due to error: {err}")
            return self._heuristic_fallback(query)

    def _heuristic_fallback(self, query: str) -> RouterDecision:
        """Fallback decision generator when API gateway is unavailable."""
        q_lower = query.lower()
        if "policy" in q_lower or "how to" in q_lower or "guideline" in q_lower:
            return RouterDecision(
                target_node=TargetNode.RAG_SEARCH,
                confidence=0.85,
                reason="LLM Adapter Heuristic: Query mentions document/policy keywords.",
                risk_level=RiskLevel.LOW,
                requires_human_approval=False
            )
        elif "how many" in q_lower or "count" in q_lower or "sales" in q_lower:
            return RouterDecision(
                target_node=TargetNode.SQL_DB,
                confidence=0.86,
                reason="LLM Adapter Heuristic: Query mentions analytical metric terms.",
                risk_level=RiskLevel.LOW,
                requires_human_approval=False
            )
        elif "slack" in q_lower or "api" in q_lower or "status" in q_lower:
            return RouterDecision(
                target_node=TargetNode.MCP_TOOLS,
                confidence=0.85,
                reason="LLM Adapter Heuristic: Query mentions MCP tool keywords.",
                risk_level=RiskLevel.LOW,
                requires_human_approval=False
            )
        else:
            return RouterDecision(
                target_node=TargetNode.DIRECT_REPLY,
                confidence=0.75,
                reason="LLM Adapter Heuristic: General query fallback.",
                risk_level=RiskLevel.LOW,
                requires_human_approval=False
            )
