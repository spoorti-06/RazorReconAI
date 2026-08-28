from __future__ import annotations

import tempfile
import unittest
from decimal import Decimal

from src.audit import AuditLog
from src.investigator import investigate
from src.razorrecon_reconcile import ReconciliationResult
from src.review_queue import ReviewQueue


class ReviewQueueTests(unittest.TestCase):
    def make_result(self) -> ReconciliationResult:
        return ReconciliationResult(
            payment_id="pay_000010", order_id="order_000010", settlement_id="set_000010",
            bank_txn_id="bank_000010", gross_amount=Decimal("1000.00"), fee=Decimal("20.00"),
            tax=Decimal("3.60"), refund_amount=Decimal("0.00"), adjustment_amount=Decimal("0.00"),
            expected_net=Decimal("976.40"), bank_amount=Decimal("900.00"),
            difference=Decimal("76.40"), status="AMOUNT_MISMATCH",
            evidence=["difference=76.40 INR"],
        )

    def test_actions_persist_and_are_audited(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            audit = AuditLog(f"{directory}/audit.jsonl")
            queue = ReviewQueue(f"{directory}/reviews.json", audit)
            item = queue.add(self.make_result(), investigate(self.make_result()))

            queue.action(item.exception_id, "send_for_review", "Needs finance verification")
            queue.action(item.exception_id, "add_note", "Requested provider settlement export")
            queue.action(item.exception_id, "mark_resolved", "Verified provider adjustment")

            restored = ReviewQueue(f"{directory}/reviews.json", audit)
            self.assertEqual(restored.items[item.exception_id].workflow_status, "RESOLVED")
            self.assertEqual(restored.items[item.exception_id].notes, ["Requested provider settlement export"])
            self.assertEqual(len(audit.events()), 4)
            self.assertEqual(audit.events()[-1].new_status, "RESOLVED")

    def test_workflow_action_requires_reason(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            audit = AuditLog(f"{directory}/audit.jsonl")
            queue = ReviewQueue(f"{directory}/reviews.json", audit)
            item = queue.add(self.make_result(), investigate(self.make_result()))

            with self.assertRaises(ValueError):
                queue.action(item.exception_id, "approve_resolution", "")


if __name__ == "__main__":
    unittest.main()