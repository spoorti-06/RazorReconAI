"""Deterministic finance-controller reports."""

from __future__ import annotations

from collections import Counter
from decimal import Decimal
from typing import Iterable

try:
    from razorrecon_reconcile import ReconciliationResult
except ModuleNotFoundError:  # Package import used by the test runner.
    from .razorrecon_reconcile import ReconciliationResult


def status_summary(results: Iterable[ReconciliationResult]) -> dict[str, int]:
    return dict(Counter(result.status for result in results))


def fee_summary(results: Iterable[ReconciliationResult]) -> Decimal:
    return sum((result.fee or Decimal("0") for result in results), Decimal("0.00"))


def refund_summary(results: Iterable[ReconciliationResult]) -> Decimal:
    return sum((result.refund_amount for result in results), Decimal("0.00"))


def unresolved_amount(results: Iterable[ReconciliationResult]) -> Decimal:
    return sum((abs(result.difference or Decimal("0")) for result in results
                if result.status != "MATCHED"), Decimal("0.00"))


def controller_metrics(results: list[ReconciliationResult]) -> dict[str, int | float | str]:
    total = len(results)
    matched = sum(result.status == "MATCHED" for result in results)
    exceptions = total - matched
    return {
        "total_payments": total,
        "total_payment_value": f"{sum((result.gross_amount or Decimal('0') for result in results), Decimal('0')):.2f}",
        "total_settled": sum(result.settlement_id is not None for result in results),
        "total_reconciled": matched,
        "reconciliation_rate": round(matched / total, 4) if total else 0.0,
        "exceptions": exceptions,
        "unresolved_amount": f"{unresolved_amount(results):.2f}",
    }