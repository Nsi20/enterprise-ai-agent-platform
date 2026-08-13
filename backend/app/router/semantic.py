"""Semantic Similarity Intent Classifier for Nexora Platform."""

import math
from typing import Optional, List, Tuple
from app.router.schemas import RouterDecision, TargetNode, RiskLevel
from app.core.config import settings

# Exemplar corpus for semantic matching
EXEMPLAR_CORPUS: List[Tuple[str, TargetNode, str]] = [
    ("What is our company's remote work policy?", TargetNode.RAG_SEARCH, "Semantic match with remote work policy handbook."),
    ("Can I work from home on Fridays?", TargetNode.RAG_SEARCH, "Semantic match with remote work policy handbook."),
    ("Where can I find the employee handbook?", TargetNode.RAG_SEARCH, "Semantic match with HR documentation."),
    ("How many employees are in the Engineering department?", TargetNode.SQL_DB, "Semantic match with structured employee count query."),
    ("Show me total sales revenue for Q3", TargetNode.SQL_DB, "Semantic match with sales metrics relational query."),
    ("List all active software engineers", TargetNode.SQL_DB, "Semantic match with employee database query."),
    ("Check the status of API endpoint payment-gateway", TargetNode.MCP_TOOLS, "Semantic match with MCP API health check tool."),
    ("Send a summary report to Slack channel #engineering", TargetNode.MCP_TOOLS, "Semantic match with MCP Slack notification tool."),
    ("Create a Jira ticket for backend bug", TargetNode.MCP_TOOLS, "Semantic match with MCP ticket creation tool."),
    ("Hello, good morning!", TargetNode.DIRECT_REPLY, "Semantic match with conversational greeting."),
    ("What can you do?", TargetNode.DIRECT_REPLY, "Semantic match with system capability inquiry.")
]

class SemanticClassifier:
    """Calculates semantic similarity between query and reference exemplars."""

    @staticmethod
    def _jaccard_similarity(str1: str, str2: str) -> float:
        """Calculates token-based Jaccard similarity score."""
        words1 = set(str1.lower().split())
        words2 = set(str2.lower().split())
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        return len(intersection) / len(union) if union else 0.0

    @classmethod
    def route(cls, query: str) -> Optional[RouterDecision]:
        """Calculates highest similarity match from exemplar corpus.
        
        Returns RouterDecision if score >= settings.LLM_CONFIDENCE_THRESHOLD.
        Returns None if score is below threshold.
        """
        best_score = 0.0
        best_match: Optional[Tuple[str, TargetNode, str]] = None

        for exemplar, node, reason in EXEMPLAR_CORPUS:
            sim = cls._jaccard_similarity(query, exemplar)
            if sim > best_score:
                best_score = sim
                best_match = (exemplar, node, reason)

        # Scaled confidence score
        confidence = min(0.95, round(0.70 + (best_score * 0.30), 4))

        if best_match and confidence >= settings.LLM_CONFIDENCE_THRESHOLD:
            _, node, reason = best_match
            return RouterDecision(
                target_node=node,
                confidence=confidence,
                reason=f"Semantic classifier: {reason}",
                risk_level=RiskLevel.LOW,
                requires_human_approval=False
            )

        return None
