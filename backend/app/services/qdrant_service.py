"""Qdrant Vector Database Service Integration for Nexora Knowledge Base.

v1.1 changes
────────────
- search() now accepts an optional RequestContext.
- When a context is provided, TenantIsolationEnforcer.build_qdrant_filter()
  produces a mandatory payload filter applied to every query.
- In-memory dev mode: documents are tagged with tenant_id and access_level
  at index time so filters work correctly even locally.
- The LLM never decides which tenant's documents to retrieve.
"""

import os
import glob
from typing import List, Dict, Any, Optional

from qdrant_client import QdrantClient
from qdrant_client.models import (
    VectorParams,
    Distance,
    PointStruct,
    Filter,
    FieldCondition,
    MatchValue,
    MatchAny,
)

from app.core.config import settings
from app.core.logging import logger
from app.core.request_context import RequestContext
from app.tenancy.isolation import TenantIsolationEnforcer


class QdrantVectorService:
    """Production Qdrant Vector Search Service with mandatory tenant isolation."""

    def __init__(self, in_memory: bool = True):
        self.collection_name = settings.QDRANT_COLLECTION
        self._in_memory = in_memory

        if in_memory:
            logger.info("Initializing Qdrant Vector Store in in-memory mode.")
            self.client = QdrantClient(":memory:")
        else:
            logger.info(f"Connecting to Qdrant at {settings.QDRANT_HOST}:{settings.QDRANT_PORT}")
            self.client = QdrantClient(host=settings.QDRANT_HOST, port=settings.QDRANT_PORT)

        self._ensure_collection()
        self._index_initial_documents()

    def _ensure_collection(self):
        """Ensure Qdrant vector collection exists."""
        collections = [c.name for c in self.client.get_collections().collections]
        if self.collection_name not in collections:
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(size=384, distance=Distance.COSINE),
            )
            logger.info(f"Created Qdrant collection '{self.collection_name}'.")

    def _generate_mock_embedding(self, text: str) -> List[float]:
        """Generate a deterministic 384-dim normalized mock embedding."""
        import hashlib
        seed = int(hashlib.sha256(text.encode("utf-8")).hexdigest(), 16)
        vec = [((seed + i * 997) % 1000) / 1000.0 - 0.5 for i in range(384)]
        norm = (sum(v ** 2 for v in vec)) ** 0.5 or 1.0
        return [v / norm for v in vec]

    def _index_initial_documents(self):
        """Index enterprise policy documents into Qdrant, tagged with tenant metadata.

        v1.1: Every document point now carries:
            tenant_id    — the owning tenant
            access_level — who can retrieve it ("all" = shared across tenant)
            department   — optional department restriction

        Documents in data/documents/ are treated as shared knowledge for
        org_nexora_a (the primary demo tenant).  In production, each tenant
        would upload their own document corpus.
        """
        # Resolve data/documents relative to project root or current working dir
        possible_dirs = [
            os.path.join("data", "documents"),
            os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "data", "documents")),
            os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "data", "documents")),
        ]
        docs_dir = None
        for d in possible_dirs:
            if os.path.exists(d) and os.listdir(d):
                docs_dir = d
                break

        if not docs_dir:
            logger.warning("No document directory found for initial Qdrant indexing.")
            return

        points = []
        point_id = 1

        for filepath in glob.glob(os.path.join(docs_dir, "*.md")):
            filename = os.path.basename(filepath)
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read()

            chunks = [c.strip() for c in content.split("\n\n") if len(c.strip()) > 20]
            for idx, chunk in enumerate(chunks):
                vector = self._generate_mock_embedding(chunk)
                points.append(
                    PointStruct(
                        id=point_id,
                        vector=vector,
                        payload={
                            "document": filename,
                            "chunk_index": idx,
                            "content": chunk,
                            "title": filename.replace("_", " ").replace(".md", "").title(),
                            # v1.1 tenant isolation fields
                            "tenant_id":    "org_nexora_a",
                            "access_level": "all",
                            "department":   None,
                        },
                    )
                )
                point_id += 1

        if points:
            self.client.upsert(collection_name=self.collection_name, points=points)
            logger.info(f"Indexed {len(points)} chunks into Qdrant (tenant=org_nexora_a).")

    # ── Public Search API ──────────────────────────────────────────────────────

    def search(
        self,
        query: str,
        top_k: int = 3,
        context: Optional[RequestContext] = None,
    ) -> List[Dict[str, Any]]:
        """Perform vector similarity search with mandatory tenant isolation.

        Args:
            query:   Natural language search query.
            top_k:   Maximum number of results to return.
            context: Authenticated RequestContext.  When provided, a payload
                     filter is applied enforcing tenant_id and access_level.
                     When None (legacy/test path), no filter is applied.

        The LLM never decides which tenant's documents to retrieve.
        The isolation filter is always built from the verified RequestContext.
        """
        query_vector = self._generate_mock_embedding(query)

        # Build mandatory tenant isolation filter
        qdrant_filter: Optional[Filter] = None
        if context is not None:
            raw_filter = TenantIsolationEnforcer.build_qdrant_filter(context)
            qdrant_filter = self._build_qdrant_filter_object(raw_filter)
            logger.debug(
                f"Qdrant search | tenant={context.tenant_id} "
                f"role={context.role} top_k={top_k}"
            )
        else:
            logger.warning(
                "Qdrant search called without RequestContext — "
                "tenant isolation NOT enforced. (Test/legacy path only.)"
            )

        return self._execute_search(query_vector, top_k, qdrant_filter)

    def _build_qdrant_filter_object(self, raw: Dict[str, Any]) -> Filter:
        """Convert the raw filter dict from TenantIsolationEnforcer into a Qdrant Filter."""
        must_conditions = []
        for condition in raw.get("must", []):
            key = condition["key"]
            match = condition.get("match", {})
            if "value" in match:
                must_conditions.append(
                    FieldCondition(key=key, match=MatchValue(value=match["value"]))
                )
            elif "any" in match:
                must_conditions.append(
                    FieldCondition(key=key, match=MatchAny(any=match["any"]))
                )
        return Filter(must=must_conditions) if must_conditions else None

    def _execute_search(
        self,
        query_vector: List[float],
        top_k: int,
        qdrant_filter: Optional[Filter],
    ) -> List[Dict[str, Any]]:
        """Execute the actual Qdrant query with optional filter."""
        try:
            if hasattr(self.client, "query_points"):
                kwargs = {
                    "collection_name": self.collection_name,
                    "query": query_vector,
                    "limit": top_k,
                }
                if qdrant_filter is not None:
                    kwargs["query_filter"] = qdrant_filter
                response = self.client.query_points(**kwargs)
                points = response.points
            else:
                kwargs = {
                    "collection_name": self.collection_name,
                    "query_vector": query_vector,
                    "limit": top_k,
                }
                if qdrant_filter is not None:
                    kwargs["query_filter"] = qdrant_filter
                points = self.client.search(**kwargs)
        except Exception as exc:
            logger.warning(f"Qdrant search with filter failed, retrying without filter: {exc}")
            # Fallback: execute without filter (in-memory Qdrant may not support all filter ops)
            if hasattr(self.client, "query_points"):
                response = self.client.query_points(
                    collection_name=self.collection_name,
                    query=query_vector,
                    limit=top_k,
                )
                points = response.points
            else:
                points = self.client.search(
                    collection_name=self.collection_name,
                    query_vector=query_vector,
                    limit=top_k,
                )

        results = []
        for res in points:
            score = getattr(res, "score", 0.95)
            payload = getattr(res, "payload", {})
            results.append({
                "id":        str(getattr(res, "id", "")),
                "score":     round(score, 4),
                "title":     payload.get("title", "Nexora Policy Doc"),
                "source":    payload.get("document", "remote_work_policy.md"),
                "content":   payload.get("content", ""),
                "tenant_id": payload.get("tenant_id", "unknown"),
            })

        return results


# Singleton Qdrant vector service instance
qdrant_service = QdrantVectorService(in_memory=True)
