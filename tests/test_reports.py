from __future__ import annotations

import unittest
from decimal import Decimal

from src.reports import controller_metrics, fee_summary, status_summary, unresolved_amount
from src.razorrecon_reconcile import ReconciliationResult


def result(status: str, difference: str = "0.00") -> ReconciliationResult:
    return ReconciliationResult(
        payment_id=status, order_id="order", settlement_id="set", bank_txn_id="bank",
        gross_amount=Decimal("100.00"), fee=Decimal("2.00"), tax=Decimal("0.36"),
        refund_amount=Decimal("1.00"), adjustment_amount=Decimal("0.00"),
        expected_net=Decimal("96.64"), bank_amount=Decimal("96.64"),
        difference=Decimal(difference), status=status, evidence=["test evidence"],
    )


class ReportTests(unittest.TestCase):
    def test_metrics_are_derived_from_results(self) -> None:
        results = [result("MATCHED"), result("AMOUNT_MISMATCH", "4.00")]
        metrics = controller_metrics(results)
        self.assertEqual(metrics["total_payments"], 2)
        self.assertEqual(metrics["total_reconciled"], 1)
        self.assertEqual(metrics["unresolved_amount"], "4.00")
        self.assertEqual(fee_summary(results), Decimal("4.00"))
        self.assertEqual(unresolved_amount(results), Decimal("4.00"))
        self.assertEqual(status_summary(results), {"MATCHED": 1, "AMOUNT_MISMATCH": 1})


if __name__ == "__main__":
    unittest.main()