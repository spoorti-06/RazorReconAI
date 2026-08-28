"""Generate deterministic Razorpay-style synthetic reconciliation data."""

from __future__ import annotations

import csv
import os
import random
from datetime import date, timedelta


DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
SEED = 20260828
PAYMENT_COUNT = 5000
START_DATE = date(2026, 1, 1)
MERCHANT_ID = "MID_DEMO_001"


def _amount(value: float) -> str:
    return f"{value:.2f}"


def _date(value: date) -> str:
    return value.isoformat()


def _write(path: str, fieldnames: list[str], rows: list[dict]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def build(seed: int = SEED, payment_count: int = PAYMENT_COUNT) -> dict[str, list[dict]]:
    rng = random.Random(seed)
    payments: list[dict] = []
    settlements: list[dict] = []
    bank_transactions: list[dict] = []
    refunds: list[dict] = []
    adjustments: list[dict] = []
    truth: list[dict] = []
    balance = 1_250_000.00

    scenarios = [
        "PERFECT_MATCH", "AMOUNT_MISMATCH", "MISSING_SETTLEMENT", "MISSING_BANK_ENTRY",
        "DUPLICATE_BANK", "DUPLICATE_SETTLEMENT", "SETTLEMENT_DELAY", "REFUND",
        "INCORRECT_UTR", "PARTIAL_SETTLEMENT", "AMBIGUOUS_REFERENCE", "UNRESOLVED",
    ]

    for index in range(1, payment_count + 1):
        payment_id = f"pay_{index:06d}"
        order_id = f"order_{index:06d}"
        payment_date = START_DATE + timedelta(days=rng.randrange(180))
        amount = round(rng.uniform(250, 25000), 2)
        scenario = scenarios[(index - 1) % len(scenarios)]
        method = rng.choice(["upi", "card", "netbanking", "wallet"])
        captured_at = payment_date + timedelta(minutes=rng.randrange(10, 720))

        payments.append({
            "payment_id": payment_id, "order_id": order_id, "merchant_id": MERCHANT_ID,
            "amount": _amount(amount), "currency": "INR", "status": "captured",
            "payment_method": method, "created_at": f"{payment_date.isoformat()}T09:00:00+05:30",
            "captured_at": f"{captured_at.isoformat()}+05:30",
        })

        if scenario == "MISSING_SETTLEMENT":
            truth.append({"payment_id": payment_id, "scenario": scenario,
                          "expected_status": "MISSING_SETTLEMENT"})
            continue

        settlement_id = f"set_{index:06d}"
        settlement_date = payment_date + timedelta(days=rng.randint(1, 4))
        if scenario == "SETTLEMENT_DELAY":
            settlement_date += timedelta(days=8)
        fee = round(amount * rng.choice([0.018, 0.02, 0.0236]), 2)
        tax = round(fee * 0.18, 2)
        refund_amount = 0.0
        adjustment_amount = 0.0

        if scenario == "REFUND":
            refund_amount = round(amount * rng.uniform(0.1, 0.5), 2)
            refunds.append({"refund_id": f"rfnd_{index:06d}", "payment_id": payment_id,
                            "refund_amount": _amount(refund_amount), "refund_date": _date(settlement_date),
                            "status": "processed"})
        if scenario in {"PARTIAL_SETTLEMENT", "UNRESOLVED"}:
            adjustment_amount = round(rng.uniform(-180, 180), 2)
            adjustments.append({
                "adjustment_id": f"adj_{index:06d}", "settlement_id": settlement_id,
                "adjustment_type": "credit_adjustment" if adjustment_amount >= 0 else "debit_adjustment",
                "amount": _amount(adjustment_amount), "description": "Synthetic settlement adjustment",
                "date": _date(settlement_date),
            })

        net_amount = round(amount - fee - tax - refund_amount + adjustment_amount, 2)
        utr = f"RZP{payment_date.strftime('%y%m%d')}{index:08d}"
        settlement = {
            "settlement_id": settlement_id, "payment_id": payment_id,
            "settlement_date": _date(settlement_date), "gross_amount": _amount(amount),
            "fee": _amount(fee), "tax": _amount(tax), "refund_amount": _amount(refund_amount),
            "adjustment_amount": _amount(adjustment_amount), "net_amount": _amount(net_amount),
            "utr": utr, "status": "partial" if scenario == "PARTIAL_SETTLEMENT" else "processed",
        }
        settlements.append(settlement)
        if scenario == "DUPLICATE_SETTLEMENT":
            settlements.append(dict(settlement))

        bank_amount = net_amount
        bank_utr = utr
        reference = f"Razorpay settlement {settlement_id} {utr}"
        if scenario == "AMOUNT_MISMATCH":
            bank_amount = round(net_amount - rng.uniform(25, 500), 2)
        elif scenario == "PARTIAL_SETTLEMENT":
            bank_amount = round(net_amount * rng.uniform(0.45, 0.8), 2)
        elif scenario == "INCORRECT_UTR":
            bank_utr = f"BAD{index:010d}"
        elif scenario == "AMBIGUOUS_REFERENCE":
            reference = "PAYMENT GATEWAY CREDIT"
        elif scenario == "UNRESOLVED":
            bank_amount = round(net_amount + rng.uniform(500, 1500), 2)
            reference = "UNKNOWN CREDIT"

        if scenario != "MISSING_BANK_ENTRY":
            balance = round(balance + bank_amount, 2)
            bank_row = {
                "bank_txn_id": f"bank_{index:06d}", "transaction_date": _date(settlement_date),
                "description": reference, "credit": _amount(bank_amount), "debit": "0.00",
                "utr": bank_utr, "reference": reference, "balance": _amount(balance),
            }
            bank_transactions.append(bank_row)
            if scenario == "DUPLICATE_BANK":
                bank_transactions.append(dict(bank_row, bank_txn_id=f"bank_{index:06d}_DUP"))

        expected_status = {
            "PERFECT_MATCH": "MATCHED", "AMOUNT_MISMATCH": "AMOUNT_MISMATCH",
            "MISSING_BANK_ENTRY": "MISSING_BANK_ENTRY", "DUPLICATE_BANK": "DUPLICATE",
            "DUPLICATE_SETTLEMENT": "DUPLICATE", "SETTLEMENT_DELAY": "DATE_MISMATCH",
            "REFUND": "MATCHED", "INCORRECT_UTR": "UNRESOLVED",
            "PARTIAL_SETTLEMENT": "PARTIAL_SETTLEMENT", "AMBIGUOUS_REFERENCE": "MATCHED",
            "UNRESOLVED": "UNRESOLVED",
        }[scenario]
        truth.append({"payment_id": payment_id, "scenario": scenario,
                      "expected_status": expected_status, "settlement_id": settlement_id,
                      "expected_net": _amount(net_amount),
                      "bank_amount": _amount(bank_amount) if scenario != "MISSING_BANK_ENTRY" else ""})

    return {"payments": payments, "settlements": settlements,
            "bank_transactions": bank_transactions, "refunds": refunds,
            "adjustments": adjustments, "truth": truth}


def write_all(world: dict[str, list[dict]]) -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    _write(os.path.join(DATA_DIR, "payments.csv"), [
        "payment_id", "order_id", "merchant_id", "amount", "currency", "status",
        "payment_method", "created_at", "captured_at",
    ], world["payments"])
    _write(os.path.join(DATA_DIR, "settlements.csv"), [
        "settlement_id", "payment_id", "settlement_date", "gross_amount", "fee", "tax",
        "refund_amount", "adjustment_amount", "net_amount", "utr", "status",
    ], world["settlements"])
    _write(os.path.join(DATA_DIR, "bank_transactions.csv"), [
        "bank_txn_id", "transaction_date", "description", "credit", "debit", "utr",
        "reference", "balance",
    ], world["bank_transactions"])
    _write(os.path.join(DATA_DIR, "refunds.csv"), [
        "refund_id", "payment_id", "refund_amount", "refund_date", "status",
    ], world["refunds"])
    _write(os.path.join(DATA_DIR, "adjustments.csv"), [
        "adjustment_id", "settlement_id", "adjustment_type", "amount", "description", "date",
    ], world["adjustments"])
    _write(os.path.join(DATA_DIR, "razorrecon_truth.csv"), [
        "payment_id", "scenario", "expected_status", "settlement_id", "expected_net", "bank_amount",
    ], world["truth"])


def main() -> None:
    world = build()
    write_all(world)
    print({name: len(rows) for name, rows in world.items()})


if __name__ == "__main__":
    main()