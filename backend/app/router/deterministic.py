"""Deterministic Rule-Based Intent Classifier for Nexora Platform."""

import re
from typing import Optional
from app.router.schemas import RouterDecision, TargetNode, RiskLevel
from app.core.config import settings

class DeterministicRouter:
    """High-precision pattern matcher for common enterprise query intents."""

    RULES = [
        # DIRECT_REPLY Patterns
        (
            [
                r"^\s*(hello|hi|hey|greetings|good\s+(morning|afternoon|evening))\b",
                r"^\s*(what\s+can\s+you\s+do|who\s+are\s+you|help(\s+me)?)\s*$"
            ],
            TargetNode.DIRECT_REPLY,
            0.99,
            "Pattern matched conversational greeting / platform capability request.",
            RiskLevel.LOW
        ),
        # RAG_SEARCH Patterns
        (
            [
                r"\b(remote\s+work|work\s+from\s+home|hybrid)\s+(policy|guideline|rules)\b",
                r"\b(company|hr|security|leave|vacation|conduct)\s+(policy|sop|handbook|doc|documentation)\b",
                r"\bwhat\s+is\s+our\s+.*(policy|sop|handbook|procedure)\b",
                r"\bhow\s+to\s+request\s+(leave|vacation|reimbursement)\b"
            ],
            TargetNode.RAG_SEARCH,
            0.96,
            "Pattern matched internal document/policy retrieval query.",
            RiskLevel.LOW
        ),
        # SQL_DB Patterns
        (
            [
                r"\bhow\s+many\s+(employees|users|customers|orders|sales|tickets)\b",
                r"\b(count|total|average|sum|metrics)\s+of\b",
                r"\bemployees\s+in\s+.*(engineering|sales|marketing|hr|finance)\b",
                r"\b(sales|revenue|order)\s+(data|metrics|report|figures)\b"
            ],
            TargetNode.SQL_DB,
            0.97,
            "Pattern matched structured SQL database query.",
            RiskLevel.LOW
        ),
        # MCP_TOOLS Patterns
        (
            [
                r"\b(check|get)\s+.*(status|health)\b",
                r"\bsend\s+.*(slack|email|message)\b",
                r"\bcreate\s+.*(ticket|jira|issue)\b",
                r"\btrigger\s+.*(workflow|pipeline|job)\b"
            ],
            TargetNode.MCP_TOOLS,
            0.95,
            "Pattern matched pre-approved low-risk MCP tool call.",
            RiskLevel.LOW
        ),
    ]

    @classmethod
    def route(cls, query: str) -> Optional[RouterDecision]:
        """Evaluates query against deterministic rule patterns.
        
        Returns RouterDecision if a pattern matches with high confidence (>= threshold).
        Returns None if no rule matches.
        """
        query_clean = query.strip()

        for patterns, target_node, confidence, reason, risk_level in cls.RULES:
            for pattern in patterns:
                if re.search(pattern, query_clean, re.IGNORECASE):
                    if confidence >= settings.LLM_CONFIDENCE_THRESHOLD:
                        return RouterDecision(
                            target_node=target_node,
                            confidence=confidence,
                            reason=reason,
                            risk_level=risk_level,
                            requires_human_approval=False
                        )

        return None
