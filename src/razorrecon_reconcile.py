"""Deterministic RazorRecon payment, settlement, and bank reconciliation."""

from __future__ import annotations

import csv
import os
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation


DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")


class ReconciliationError(ValueError):
    """Raised when an input CSV cannot be safely reconciled."""


@dataclass(frozen=True)
class ReconciliationRules:
    amount_tolerance: Decimal = Decimal("0.01")
    settlement_date_tolerance_days: int = 7
    bank_date_tolerance_days: int = 2


@dataclass
class ReconciliationResult:
    payment_id: str
    order_id: str
    settlement_id: str | None
    bank_txn_id: str | None
    gross_amount: Decimal | None
    fee: Decimal | None
    tax: Decimal | None
    refund_amount: Decimal
    adjustment_amount: Decimal
    expected_net: Decimal | None
    bank_amount: Decimal | None
    difference: Decimal | None
    status: str
    evidence: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "payment_id": self.payment_id,
            "order_id": self.order_id,
            "settlement_id": self.settlement_id,
            "bank_txn_id": self.bank_txn_id,
            "gross_amount": _text(self.gross_amount),
            "fee": _text(self.fee),
            "tax": _text(self.tax),
            "refund_amount": _text(self.refund_amount),
            "adjustment_amount": _text(self.adjustment_amount),
            "expected_net": _text(self.expected_net),
            "bank_amount": _text(self.bank_amount),
            "difference": _text(self.difference),
            "status": self.status,
            "evidence": list(self.evidence),
        }


def _text(value: Decimal | None) -> str | None:
    return f"{value:.2f}" if value is not None else None


def _money(value: str, field_name: str) -> Decimal:
    try:
        return Decimal(value.strip().replace(",", "").replace("₹", ""))
    except (AttributeError, InvalidOperation) as exc:
        raise ReconciliationError(f"Invalid amount in {field_name}: {value!r}") from exc


def _parse_date(value: str, field_name: str) -> date:
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError) as exc:
        raise ReconciliationError(f"Invalid date in {field_name}: {value!r}") from exc


def _read_csv(data_dir: str, filename: str, required: set[str]) -> list[dict[str, str]]:
    path = os.path.join(data_dir, filename)
    try:
        with open(path, newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            headers = set(reader.fieldnames or [])
            missing = sorted(required - headers)
            if missing:
                raise ReconciliationError(f"{filename} missing columns: {', '.join(missing)}")
            return list(reader)
    except FileNotFoundError as exc:
        raise ReconciliationError(f"Missing input file: {filename}") from exc


def _days_between(left: date, right: date) -> int:
    return abs((left - right).days)


def _unique_by(rows: list[dict[str, str]], key: str) -> dict[str, list[dict[str, str]]]:
    grouped: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        grouped.setdefault(row[key], []).append(row)
    return grouped


def reconcile(data_dir: str = DATA_DIR,
              rules: ReconciliationRules = ReconciliationRules()) -> list[ReconciliationResult]:
    payments = _read_csv(data_dir, "payments.csv", {
        "payment_id", "order_id", "amount", "status", "created_at",
    })
    settlements = _read_csv(data_dir, "settlements.csv", {
        "settlement_id", "payment_id", "settlement_date", "gross_amount", "fee", "tax",
        "refund_amount", "adjustment_amount", "net_amount", "utr", "status",
    })
    banks = _read_csv(data_dir, "bank_transactions.csv", {
        "bank_txn_id", "transaction_date", "description", "credit", "utr", "reference",
    })
    refunds = _read_csv(data_dir, "refunds.csv", {
        "refund_id", "payment_id", "refund_amount", "refund_date", "status",
    })
    adjustments = _read_csv(data_dir, "adjustments.csv", {
        "adjustment_id", "settlement_id", "adjustment_type", "amount", "description", "date",
    })

    settlements_by_payment = _unique_by(settlements, "payment_id")
    refunds_by_payment = _unique_by(refunds, "payment_id")
    bank_index = _build_bank_index(banks)
    adjustments_by_settlement = _unique_by(adjustments, "settlement_id")
    used_bank_ids: set[str] = set()
    results: list[ReconciliationResult] = []

    for payment in payments:
        payment_id = payment["payment_id"]
        payment_date = _parse_date(payment["created_at"][:10], "payments.created_at")
        payment_amount = _money(payment["amount"], "payments.amount")
        payment_settlements = settlements_by_payment.get(payment_id, [])
        evidence = [f"payment amount={payment_amount:.2f} INR", f"payment status={payment['status']}"]

        if not payment_settlements:
            results.append(ReconciliationResult(
                payment_id, payment["order_id"], None, None, payment_amount, None, None,
                Decimal("0"), Decimal("0"), None, None, None, "MISSING_SETTLEMENT",
                evidence + ["no settlement record references this payment"],
            ))
            continue

        settlement_ids = {row["settlement_id"] for row in payment_settlements}
        if len(payment_settlements) != len(settlement_ids):
            settlement = payment_settlements[0]
            results.append(_result_from_settlement(
                payment, settlement, None, "DUPLICATE",
                evidence + ["multiple settlement rows reference the same payment"],
            ))
            continue

        settlement = payment_settlements[0]
        settlement_date = _parse_date(settlement["settlement_date"], "settlements.settlement_date")
        expected_net, fee, tax, refund_amount, adjustment_amount = _settlement_values(
            settlement, refunds_by_payment.get(payment_id, []), payment_id,
        )
        adjustment_rows = adjustments_by_settlement.get(settlement["settlement_id"], [])
        declared_adjustment = sum((_money(row["amount"], "adjustments.amount")
                                   for row in adjustment_rows), Decimal("0"))
        evidence += [
            f"settlement {settlement['settlement_id']} gross={payment_amount:.2f} INR",
            f"net formula={payment_amount:.2f}-{fee:.2f}-{tax:.2f}-{refund_amount:.2f}+{adjustment_amount:.2f}",
        ]
        if declared_adjustment != adjustment_amount:
            evidence.append(
                f"adjustment records total={declared_adjustment:.2f} INR, settlement declares={adjustment_amount:.2f} INR"
            )

        bank_candidates = _bank_candidates(bank_index, settlement, settlement_date, rules)
        if not bank_candidates:
            results.append(ReconciliationResult(
                payment_id, payment["order_id"], settlement["settlement_id"], None,
                payment_amount, fee, tax, refund_amount, adjustment_amount, expected_net,
                None, None, "MISSING_BANK_ENTRY", evidence + ["no bank credit matched UTR, reference, and date window"],
            ))
            continue

        if len(bank_candidates) > 1:
            bank = bank_candidates[0]
            results.append(_result_from_settlement(
                payment, settlement, bank, "DUPLICATE",
                evidence + ["multiple bank credits matched this settlement"],
            ))
            continue

        bank = bank_candidates[0]
        used_bank_ids.add(bank["bank_txn_id"])
        bank_amount = _money(bank["credit"], "bank_transactions.credit")
        difference = round(expected_net - bank_amount, 2)
        evidence.append(f"bank credit={bank_amount:.2f} INR")

        status = "MATCHED"
        explicit_reference = settlement["settlement_id"] in bank["reference"] or settlement["settlement_id"] in bank["description"]
        if not explicit_reference and abs(difference) > rules.amount_tolerance:
            status = "UNRESOLVED"
            evidence.append("bank UTR matched, but reference does not identify the settlement")
        elif _days_between(payment_date, settlement_date) > rules.settlement_date_tolerance_days:
            status = "DATE_MISMATCH"
            evidence.append(f"settlement is {_days_between(payment_date, settlement_date)} days after payment")
        elif settlement["status"].lower() == "partial" or bank_amount < expected_net - rules.amount_tolerance:
            status = "PARTIAL_SETTLEMENT" if settlement["status"].lower() == "partial" else "AMOUNT_MISMATCH"
            evidence.append(f"difference={difference:.2f} INR")
        elif abs(difference) > rules.amount_tolerance:
            status = "AMOUNT_MISMATCH"
            evidence.append(f"difference={difference:.2f} INR")
        if bank["utr"] != settlement["utr"]:
            status = "UNRESOLVED"
            evidence.append("bank UTR differs from settlement UTR")
        if not settlement["refund_amount"] == _text(refund_amount):
            status = "REFUND_MISMATCH"
            evidence.append("settlement refund does not equal refund records")
        if declared_adjustment != adjustment_amount:
            status = "UNRESOLVED"
            evidence.append("settlement adjustment does not equal adjustment records")

        results.append(ReconciliationResult(
            payment_id, payment["order_id"], settlement["settlement_id"], bank["bank_txn_id"],
            payment_amount, fee, tax, refund_amount, adjustment_amount, expected_net,
            bank_amount, difference, status, evidence,
        ))

    return results


def _settlement_values(settlement: dict[str, str], payment_refunds: list[dict[str, str]], payment_id: str):
    gross = _money(settlement["gross_amount"], "settlements.gross_amount")
    fee = _money(settlement["fee"], "settlements.fee")
    tax = _money(settlement["tax"], "settlements.tax")
    settlement_refund = _money(settlement["refund_amount"], "settlements.refund_amount")
    adjustment = _money(settlement["adjustment_amount"], "settlements.adjustment_amount")
    refund_total = sum((_money(row["refund_amount"], "refunds.refund_amount")
                        for row in payment_refunds), Decimal("0"))
    return (round(gross - fee - tax - refund_total + adjustment, 2), fee, tax,
            refund_total, adjustment)


def _build_bank_index(banks: list[dict[str, str]]) -> dict[str, list[dict[str, str]]]:
    indexed: dict[str, list[dict[str, str]]] = {}
    for bank in banks:
        indexed.setdefault(bank["utr"], []).append(bank)
        description = bank["description"]
        reference = bank["reference"]
        for token in (description, reference):
            words = token.split()
            for word in words:
                if word.startswith("set_"):
                    indexed.setdefault(word, []).append(bank)
    return indexed


def _bank_candidates(bank_index: dict[str, list[dict[str, str]]], settlement: dict[str, str], settlement_date: date,
                     rules: ReconciliationRules) -> list[dict[str, str]]:
    settlement_id = settlement["settlement_id"]
    utr = settlement["utr"]
    candidates = []
    candidate_rows = bank_index.get(utr, []) + bank_index.get(settlement_id, [])
    seen: set[str] = set()
    for bank in candidate_rows:
        if bank["bank_txn_id"] in seen:
            continue
        seen.add(bank["bank_txn_id"])
        bank_date = _parse_date(bank["transaction_date"], "bank_transactions.transaction_date")
        has_identifier = bank["utr"] == utr or settlement_id in bank["reference"] or settlement_id in bank["description"]
        if has_identifier and _days_between(bank_date, settlement_date) <= rules.bank_date_tolerance_days:
            candidates.append(bank)
    return candidates


def _result_from_settlement(payment: dict[str, str], settlement: dict[str, str],
                            bank: dict[str, str] | None, status: str,
                            evidence: list[str]) -> ReconciliationResult:
    expected_net, fee, tax, refund_amount, adjustment_amount = _settlement_values(settlement, [], payment["payment_id"])
    bank_amount = _money(bank["credit"], "bank_transactions.credit") if bank else None
    return ReconciliationResult(
        payment["payment_id"], payment["order_id"], settlement["settlement_id"],
        bank["bank_txn_id"] if bank else None, _money(settlement["gross_amount"], "settlements.gross_amount"),
        fee, tax, refund_amount, adjustment_amount, expected_net, bank_amount,
        round(expected_net - bank_amount, 2) if bank_amount is not None else None,
        status, evidence,
    )


if __name__ == "__main__":
    from collections import Counter

    output = reconcile()
    print({"payments": len(output), "by_status": dict(Counter(row.status for row in output))})