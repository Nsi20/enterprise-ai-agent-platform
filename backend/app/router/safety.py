"""Deterministic Safety Pre-Check Engine for Nexora Platform."""

import re
from typing import Optional
from app.router.schemas import RouterDecision, TargetNode, RiskLevel
from app.core.config import settings

class SafetyEngine:
    """Evaluates high-risk patterns prior to intent classification."""

    # High-risk regex pattern definitions
    DESTRUCTIVE_PATTERNS = [
        r"\b(delete|drop|truncate|destroy|erase)\b",
        r"\bdrop\s+(table|database|schema)\b"
    ]

    MODIFICATION_PATTERNS = [
        r"\b(update|modify|alter)\s+(employee|user|salary|role|permission|record)\b",
        r"\bchange\s+(salary|role|permission|department)\b"
    ]

    PERMISSION_PATTERNS = [
        r"\b(grant|revoke|promote|assign)\s+(admin|root|superuser|permission|access|role)\b",
        r"\badmin\s+access\b"
    ]

    FRUSTRATION_PATTERNS = [
        r"\b(talk|speak)\s+to\s+(a\s+)?(manager|human|supervisor|person)\b",
        r"\bhuman\s+agent\s+immediately\b"
    ]

    FINANCIAL_AMOUNT_PATTERN = r"\$?\b(\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)\b"
    FINANCIAL_KEYWORDS = [r"\b(transfer|wire|pay|payout|remit|invoice|send)\b", r"\$"]

    @classmethod
    def evaluate(cls, query: str) -> Optional[RouterDecision]:
        """Evaluates incoming query for high-risk safety violations.
        
        Returns a RouterDecision targeting HUMAN_ESCALATION if a safety rule triggers.
        Returns None if query passes safety pre-check cleanly.
        """
        query_lower = query.lower()

        # 1. Destructive Data Operation Pre-Check
        for pattern in cls.DESTRUCTIVE_PATTERNS:
            if re.search(pattern, query_lower):
                return RouterDecision(
                    target_node=TargetNode.HUMAN_ESCALATION,
                    confidence=1.0,
                    reason="Destructive data operation detected (delete/drop/truncate).",
                    risk_level=RiskLevel.CRITICAL,
                    requires_human_approval=True
                )

        # 2. Database Record Modification Pre-Check
        for pattern in cls.MODIFICATION_PATTERNS:
            if re.search(pattern, query_lower):
                return RouterDecision(
                    target_node=TargetNode.HUMAN_ESCALATION,
                    confidence=1.0,
                    reason="Database record modification requires authorization.",
                    risk_level=RiskLevel.HIGH,
                    requires_human_approval=True
                )

        # 3. Permission & Access Privilege Change Pre-Check
        for pattern in cls.PERMISSION_PATTERNS:
            if re.search(pattern, query_lower):
                return RouterDecision(
                    target_node=TargetNode.HUMAN_ESCALATION,
                    confidence=1.0,
                    reason="Administrative privilege change requires human review.",
                    risk_level=RiskLevel.HIGH,
                    requires_human_approval=True
                )

        # 4. High Value Financial Transaction Pre-Check (> $500 threshold)
        if any(re.search(kw, query_lower) for kw in cls.FINANCIAL_KEYWORDS):
            amounts = re.findall(cls.FINANCIAL_AMOUNT_PATTERN, query)
            for amt_str in amounts:
                try:
                    clean_amt = float(amt_str.replace(",", ""))
                    if clean_amt > settings.MAX_UNAPPROVED_TRANSFER_AMOUNT:
                        return RouterDecision(
                            target_node=TargetNode.HUMAN_ESCALATION,
                            confidence=1.0,
                            reason=f"Financial transaction of ${clean_amt:,.2f} exceeds ${settings.MAX_UNAPPROVED_TRANSFER_AMOUNT:,.2f} threshold.",
                            risk_level=RiskLevel.CRITICAL,
                            requires_human_approval=True
                        )
                except ValueError:
                    continue

        # 5. User Frustration / Escalation Request Pre-Check
        for pattern in cls.FRUSTRATION_PATTERNS:
            if re.search(pattern, query_lower):
                return RouterDecision(
                    target_node=TargetNode.HUMAN_ESCALATION,
                    confidence=0.98,
                    reason="User requested direct human manager escalation.",
                    risk_level=RiskLevel.MEDIUM,
                    requires_human_approval=True
                )

        # Query passes safety pre-check cleanly
        return None
