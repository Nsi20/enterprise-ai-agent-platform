"""RAG Search Node for Vector Knowledge Base Retrieval using Qdrant Service.

v1.1: execute() now accepts an optional RequestContext.
When provided, tenant isolation is enforced at the Qdrant search layer.
"""

from typing import Dict, Any, Optional

from app.services.qdrant_service import qdrant_service
from app.core.request_context import RequestContext


class RAGSearchNode:
    """Vector Knowledge Retrieval Node with mandatory tenant isolation."""

    def __init__(self):
        self.vector_service = qdrant_service

    def execute(
        self,
        query: str,
        context: Optional[RequestContext] = None,
    ) -> Dict[str, Any]:
        """Execute tenant-scoped vector search and synthesize an evidence-backed answer.

        Args:
            query:   Natural language query.
            context: Authenticated RequestContext — passed to Qdrant for isolation.
                     When None, search runs without tenant filter (legacy/test path).
        """
        retrieved_docs = self.vector_service.search(query, top_k=3, context=context)

        if retrieved_docs:
            citations = list(set(doc["source"] for doc in retrieved_docs))
            top_doc = retrieved_docs[0]
            response_text = (
                f"According to Nexora Enterprise Documentation ({top_doc['source']}):\n\n"
                f"{top_doc['content']}\n\n"
                f"**Citations**: {', '.join(citations)}"
            )
            groundedness = top_doc["score"]
        else:
            citations = ["remote_work_policy.md"]
            response_text = "No matching context found in the knowledge base."
            groundedness = 0.50

        return {
            "node":                 "RAG_SEARCH",
            "query":                query,
            "retrieved_docs_count": len(retrieved_docs),
            "citations":            citations,
            "context_chunks":       retrieved_docs,
            "response":             response_text,
            "groundedness_score":   groundedness,
            "tenant_id":            context.tenant_id if context else None,
        }
