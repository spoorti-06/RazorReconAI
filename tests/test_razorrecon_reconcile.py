from __future__ import annotations

import csv
import os
import tempfile
import unittest
from unittest.mock import patch

from src.generate_razorrecon_data import build, write_all
from src.razorrecon_reconcile import ReconciliationError, reconcile


class RazorReconReconciliationTests(unittest.TestCase):
    def test_generated_scenarios_have_expected_statuses(self) -> None:
        with tempfile.TemporaryDirectory() as data_dir:
            with patch("src.generate_razorrecon_data.DATA_DIR", data_dir):
                write_all(build(payment_count=120))

            results = {row.payment_id: row.status for row in reconcile(data_dir)}
            with open(os.path.join(data_dir, "razorrecon_truth.csv"), newline="", encoding="utf-8") as handle:
                truth = list(csv.DictReader(handle))

            self.assertEqual(len(results), 120)
            for row in truth:
                self.assertEqual(results[row["payment_id"]], row["expected_status"])

    def test_result_exposes_deterministic_difference_and_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as data_dir:
            with patch("src.generate_razorrecon_data.DATA_DIR", data_dir):
                write_all(build(payment_count=120))

            mismatch = next(row for row in reconcile(data_dir) if row.status == "AMOUNT_MISMATCH")
            self.assertIsNotNone(mismatch.expected_net)
            self.assertIsNotNone(mismatch.bank_amount)
            self.assertEqual(mismatch.difference, mismatch.expected_net - mismatch.bank_amount)
            self.assertTrue(any("difference=" in item for item in mismatch.evidence))

    def test_malformed_amount_fails_safely(self) -> None:
        with tempfile.TemporaryDirectory() as data_dir:
            with patch("src.generate_razorrecon_data.DATA_DIR", data_dir):
                write_all(build(payment_count=1))
            path = os.path.join(data_dir, "payments.csv")
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
            lines = text.splitlines()
            fields = lines[0].split(",")
            amount_index = fields.index("amount")
            values = lines[1].split(",")
            values[amount_index] = "not-a-number"
            with open(path, "w", encoding="utf-8", newline="") as handle:
                handle.write(lines[0] + "\n" + ",".join(values) + "\n")

            with self.assertRaises(ReconciliationError):
                reconcile(data_dir)

    def test_missing_required_column_fails_safely(self) -> None:
        with tempfile.TemporaryDirectory() as data_dir:
            with patch("src.generate_razorrecon_data.DATA_DIR", data_dir):
                write_all(build(payment_count=1))
            path = os.path.join(data_dir, "bank_transactions.csv")
            with open(path, "w", encoding="utf-8", newline="") as handle:
                handle.write("bank_txn_id,credit\nbank_1,10.00\n")

            with self.assertRaises(ReconciliationError):
                reconcile(data_dir)

    def test_empty_dataset_is_valid_and_returns_no_results(self) -> None:
        with tempfile.TemporaryDirectory() as data_dir:
            with patch("src.generate_razorrecon_data.DATA_DIR", data_dir):
                write_all(build(payment_count=0))

            self.assertEqual(reconcile(data_dir), [])


if __name__ == "__main__":
    unittest.main()