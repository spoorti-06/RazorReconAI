"""Human review queue for deterministic reconciliation exceptions."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field

try:
    from audit import AuditLog
    from investigator import Investigation
    from razorrecon_reconcile import ReconciliationResult
except ModuleNotFoundError:  # Package import used by the test runner.
    from .audit import AuditLog
    from .investigator import Investigation
    from .razorrecon_reconcile import ReconciliationResult


REVIEW_STATUSES = {"OPEN", "HUMAN_REVIEW", "APPROVED", "REJECTED", "RESOLVED"}


@dataclass
class ReviewItem:
    exception_id: str
    payment_id: str
    reconciliation_status: str
    workflow_status: str
    amount: str | None
    difference: str | None
    ai_confidence: float
    ai_explanation: str
    recommendation: str
    evidence: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


class ReviewQueue:
    def __init__(self, path: str, audit_log: AuditLog) -> None:
        self.path = path
        self.audit_log = audit_log
        self.items: dict[str, ReviewItem] = self._load()

    def add(self, result: ReconciliationResult, investigation: Investigation) -> ReviewItem:
        exception_id = f"EX-{result.payment_id.upper()}"
        item = ReviewItem(
            exception_id=exception_id, payment_id=result.payment_id,
            reconciliation_status=result.status, workflow_status="OPEN",
            amount=_value(result.expected_net), difference=_value(result.difference),
            ai_confidence=investigation.confidence_score,
            ai_explanation=investigation.explanation,
            recommendation=investigation.recommendation,
            evidence=list(investigation.evidence),
        )
        self.items[exception_id] = item
        self._save()
        self.audit_log.record(
            result.payment_id, "NOT_IN_QUEUE", "OPEN", "create_exception",
            "Deterministic reconciliation exception requires review.",
            ai_recommendation=investigation.recommendation,
        )
        return item

    def action(self, exception_id: str, action: str, reason: str,
               actor: str = "Finance Reviewer") -> ReviewItem:
        if exception_id not in self.items:
            raise KeyError(f"Unknown exception: {exception_id}")
        item = self.items[exception_id]
        transitions = {
            "approve_resolution": "APPROVED",
            "reject_recommendation": "REJECTED",
            "mark_resolved": "RESOLVED",
            "send_for_review": "HUMAN_REVIEW",
        }
        if action == "add_note":
            if not reason.strip():
                raise ValueError("A note cannot be empty")
            item.notes.append(reason.strip())
            self._save()
            self.audit_log.record(item.payment_id, item.workflow_status, item.workflow_status,
                                  action, reason, actor=actor,
                                  ai_recommendation=item.recommendation,
                                  human_decision=reason)
            return item
        if action not in transitions:
            raise ValueError(f"Unsupported review action: {action}")
        if not reason.strip():
            raise ValueError("A workflow action requires a reason")
        previous = item.workflow_status
        item.workflow_status = transitions[action]
        self._save()
        self.audit_log.record(
            item.payment_id, previous, item.workflow_status, action, reason,
            actor=actor, ai_recommendation=item.recommendation, human_decision=reason,
        )
        return item

    def _load(self) -> dict[str, ReviewItem]:
        if not os.path.exists(self.path):
            return {}
        with open(self.path, encoding="utf-8") as handle:
            return {row["exception_id"]: ReviewItem(**row) for row in json.load(handle)}

    def _save(self) -> None:
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as handle:
            json.dump([asdict(item) for item in self.items.values()], handle, indent=2)


def _value(value) -> str | None:
    return f"{value:.2f}" if value is not None else None