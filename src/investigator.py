"""Evidence-grounded exception investigation for RazorRecon.

This module explains reconciliation outcomes; it does not calculate or change them.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from decimal import Decimal

try:
    from razorrecon_reconcile import ReconciliationResult
    from razorrecon_policy import policy_for
except ModuleNotFoundError:  # Package import used by the test runner.
    from .razorrecon_reconcile import ReconciliationResult
    from .razorrecon_policy import policy_for


HIGH_RISK_STATUSES = {
    "AMOUNT_MISMATCH", "DUPLICATE", "MISSING_SETTLEMENT", "MISSING_BANK_ENTRY",
    "DATE_MISMATCH", "REFUND_MISMATCH", "PARTIAL_SETTLEMENT", "UNRESOLVED",
}


@dataclass(frozen=True)
class Investigation:
    payment_id: str
    status: str
    explanation: str
    likely_cause: str
    evidence: list[str]
    confidence_score: float
    reasoning_summary: str
    recommendation: str
    requires_human_review: bool
    policy_id: str = "RECON-000"
    policy_title: str = "Unknown reconciliation status"

    def as_dict(self) -> dict:
        return asdict(self)


def _inr(value: Decimal | None) -> str:
    return f"INR {value:,.2f}" if value is not None else "unknown amount"


def investigate(result: ReconciliationResult) -> Investigation:
    """Explain one result using only its deterministic fields and evidence."""
    evidence = list(result.evidence)
    if not evidence:
        return Investigation(
            result.payment_id, result.status,
            "Insufficient evidence — human review required.",
            "Insufficient evidence", [], 0.0,
            "No reconciliation evidence was supplied.",
            "Send to human review.", True,
        )

    status = result.status
    policy_id, policy_title = policy_for(status)
    difference = _inr(result.difference)
    explanations = {
        "MATCHED": (
            f"Payment {result.payment_id} reconciles to settlement {result.settlement_id} "
            f"and bank transaction {result.bank_txn_id} with no material difference.",
            "Expected settlement and bank credit agree.",
            "No action required; retain the evidence in the audit trail.",
            0.98,
        ),
        "AMOUNT_MISMATCH": (
            f"The bank credit differs from the expected settlement by {difference}.",
            "Unexplained settlement or bank amount difference.",
            "Investigate the fee, refund, or adjustment records before posting a correction.",
            0.91,
        ),
        "PARTIAL_SETTLEMENT": (
            f"The bank credit is lower than the expected settlement by {difference}.",
            "The settlement appears to have been released partially.",
            "Confirm the remaining balance and expected release date with the payment provider.",
            0.88,
        ),
        "MISSING_SETTLEMENT": (
            "The payment has no corresponding settlement record.",
            "Settlement export may be incomplete or the payment is not yet settled.",
            "Check the provider settlement export and settlement status.",
            0.96,
        ),
        "MISSING_BANK_ENTRY": (
            "The settlement has no matching bank credit in the permitted date window.",
            "Bank feed may be delayed, incomplete, or the deposit is still pending.",
            "Refresh the bank feed and verify the settlement UTR with the bank.",
            0.95,
        ),
        "DUPLICATE": (
            "More than one settlement or bank credit matched the payment.",
            "Duplicate settlement or bank-feed record.",
            "Hold posting and remove or mark the duplicate only after finance verification.",
            0.97,
        ),
        "DATE_MISMATCH": (
            "The settlement date falls outside the configured payment timing tolerance.",
            "Delayed or backdated settlement.",
            "Verify the settlement lifecycle and retain the provider timestamp.",
            0.89,
        ),
        "REFUND_MISMATCH": (
            "The settlement refund amount does not agree with the refund records.",
            "Refund export and settlement data are inconsistent.",
            "Compare refund IDs and statuses before resolving the exception.",
            0.94,
        ),
        "UNRESOLVED": (
            "The available identifiers or amount evidence do not safely explain the bank credit.",
            "Insufficient or conflicting settlement evidence.",
            "Insufficient evidence — human review required.",
            0.62,
        ),
    }
    explanation, cause, recommendation, confidence = explanations.get(
        status,
        (f"Reconciliation returned status {status}.", "Unknown reconciliation condition.",
         "Insufficient evidence — human review required.", 0.40),
    )
    requires_review = status in HIGH_RISK_STATUSES or confidence < 0.70
    return Investigation(
        result.payment_id, status, explanation, cause, evidence, confidence,
        f"Reviewed {len(evidence)} deterministic evidence item(s) for status {status}.",
        recommendation, requires_review, policy_id, policy_title,
    )