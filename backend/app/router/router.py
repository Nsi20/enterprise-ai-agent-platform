"""Central Intent Router Orchestration Engine with RBAC & Immutable Audit Logging."""

import time
import uuid
from datetime import datetime, timezone
from app.router.schemas import RouterRequest, RouterResponse, RouterDecision, TargetNode, RiskLevel
from app.router.safety import SafetyEngine
from app.router.deterministic import DeterministicRouter
from app.router.semantic import SemanticClassifier
from app.router.llm_adapter import LLMRouterAdapter
from app.core.auth import RBACEngine
from app.core.audit import audit_logger
from app.core.logging import logger

class IntentRouter:
    """Central Intent Router coordinating safety pre-check, RBAC authorization, deterministic rules, semantic matching, and LLM fallback."""

    def __init__(self):
        self.llm_adapter = LLMRouterAdapter()

    def route_query(self, request: RouterRequest) -> RouterResponse:
        """Executes multi-stage routing pipeline on incoming request payload."""
        start_time = time.perf_counter()
        query = request.query.strip()
        request_id = f"req_{uuid.uuid4().hex[:8]}"
        user_id = request.user_id or "usr_default_01"

        logger.info(f"Processing query routing [req_id={request_id}, user={user_id}]: '{query}'")

        # 1. Fetch User Identity & Role
        user = RBACEngine.get_identity(user_id)

        # 2. STAGE 1: Safety Pre-Check
        safety_decision = SafetyEngine.evaluate(query)
        if safety_decision is not None:
            logger.info(f"Safety Pre-check triggered: {safety_decision.target_node} ({safety_decision.reason})")
            return self._build_response_and_audit(request_id, user.user_id, user.role.value, query, safety_decision, start_time)

        # 3. STAGE 2: Deterministic Rule Classifier
        rule_decision = DeterministicRouter.route(query)
        decision_candidate = rule_decision

        # 4. STAGE 3: Semantic Exemplar Classifier
        if decision_candidate is None:
            semantic_decision = SemanticClassifier.route(query)
            decision_candidate = semantic_decision

        # 5. STAGE 4: LLM Router Adapter (Probabilistic Fallback)
        if decision_candidate is None:
            logger.info("Invoking LLM Router Adapter for low-confidence query.")
            decision_candidate = self.llm_adapter.route(query)

        # 6. STAGE 5: Post-Classification Safety & RBAC Authorization Evaluation
        post_safety = SafetyEngine.evaluate(query)
        if post_safety is not None:
            decision_candidate = post_safety
        else:
            rbac_check = RBACEngine.check_permission(user_id, decision_candidate.target_node, decision_candidate.risk_level)
            if not rbac_check["authorized"]:
                logger.warning(f"RBAC Authorization Blocked: User {user_id} ({user.role}) attempted unauthorized action '{decision_candidate.target_node.value}'.")
                decision_candidate = RouterDecision(
                    target_node=TargetNode.HUMAN_ESCALATION,
                    confidence=1.0,
                    reason=f"RBAC Security Violation: {rbac_check['reason']}",
                    risk_level=RiskLevel.HIGH,
                    requires_human_approval=True
                )

        return self._build_response_and_audit(request_id, user.user_id, user.role.value, query, decision_candidate, start_time)

    def _build_response_and_audit(
        self, 
        request_id: str, 
        user_id: str, 
        user_role: str, 
        query: str, 
        decision: RouterDecision, 
        start_time: float
    ) -> RouterResponse:
        """Constructs standardized RouterResponse and logs immutable audit event."""
        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
        timestamp_str = datetime.now(timezone.utc).isoformat()

        # Log to Immutable Enterprise Audit Trail
        audit_logger.log_event(
            request_id=request_id,
            user_id=user_id,
            user_role=user_role,
            query=query,
            target_node=decision.target_node.value,
            confidence=decision.confidence,
            risk_level=decision.risk_level.value,
            requires_human_approval=decision.requires_human_approval,
            execution_status="ROUTED"
        )

        return RouterResponse(
            request_id=request_id,
            query=query,
            decision=decision,
            execution_status="ROUTED",
            latency_ms=elapsed_ms,
            timestamp=timestamp_str
        )
