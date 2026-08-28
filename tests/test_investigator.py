from __future__ import annotations

import unittest
from decimal import Decimal

from src.investigator import investigate
from src.razorrecon_reconcile import ReconciliationResult


def make_result(status: str, evidence: list[str] | None = None) -> ReconciliationResult:
    supplied_evidence = ["bank credit=9500.00 INR"] if evidence is None else evidence
    return ReconciliationResult(
        payment_id="pay_000001", order_id="order_000001", settlement_id="set_000001",
        bank_txn_id="bank_000001", gross_amount=Decimal("10000.00"), fee=Decimal("200.00"),
        tax=Decimal("36.00"), refund_amount=Decimal("0.00"), adjustment_amount=Decimal("0.00"),
        expected_net=Decimal("9764.00"), bank_amount=Decimal("9500.00"),
        difference=Decimal("264.00"), status=status, evidence=supplied_evidence,
    )


class InvestigatorTests(unittest.TestCase):
    def test_amount_mismatch_preserves_evidence_and_requires_review(self) -> None:
        evidence = ["bank credit=9500.00 INR", "difference=264.00 INR"]
        decision = investigate(make_result("AMOUNT_MISMATCH", evidence))

        self.assertEqual(decision.evidence, evidence)
        self.assertIn("INR 264.00", decision.explanation)
        self.assertGreaterEqual(decision.confidence_score, 0.90)
        self.assertTrue(decision.requires_human_review)

    def test_empty_evidence_fails_safely(self) -> None:
        decision = investigate(make_result("UNRESOLVED", []))

        self.assertEqual(decision.confidence_score, 0.0)
        self.assertEqual(decision.explanation, "Insufficient evidence — human review required.")
        self.assertTrue(decision.requires_human_review)

    def test_matched_result_does_not_require_review(self) -> None:
        decision = investigate(make_result("MATCHED"))

        self.assertFalse(decision.requires_human_review)
        self.assertEqual(decision.recommendation, "No action required; retain the evidence in the audit trail.")


if __name__ == "__main__":
    unittest.main()