from __future__ import annotations

import unittest
from unittest.mock import patch

import pandas as pd


class RazorReconAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch("streamlit.set_page_config"):
            from src.razorrecon_app import finance_answer
        cls.finance_answer = staticmethod(finance_answer)

    def setUp(self) -> None:
        self.rows = pd.DataFrame([
            {"payment_id": "pay_1", "expected_net_num": 1000.0, "difference_num": 20.0, "status": "AMOUNT_MISMATCH"},
            {"payment_id": "pay_2", "expected_net_num": 500.0, "difference_num": 0.0, "status": "MATCHED"},
        ])
        self.exceptions = self.rows[self.rows["status"] != "MATCHED"]

    def test_unresolved_answer_uses_current_rows(self) -> None:
        answer = self.finance_answer("How much money is unresolved?", self.rows, self.exceptions)
        self.assertIn("₹20", answer)

    def test_status_question_reports_exception_count(self) -> None:
        answer = self.finance_answer("How many settlements failed reconciliation?", self.rows, self.exceptions)
        self.assertIn("1", answer)

    def test_mismatch_question_reports_actual_statuses(self) -> None:
        answer = self.finance_answer("What are the top reasons for mismatches?", self.rows, self.exceptions)
        self.assertIn("AMOUNT_MISMATCH", answer)


if __name__ == "__main__":
    unittest.main()