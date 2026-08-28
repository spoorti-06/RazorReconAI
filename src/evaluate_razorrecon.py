"""Evaluate RazorRecon reconciliation against generated scenario truth."""

from __future__ import annotations

import csv
import json
import os
import time
from collections import Counter, defaultdict

from razorrecon_reconcile import reconcile


DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")


def _truth() -> dict[str, str]:
    with open(os.path.join(DATA_DIR, "razorrecon_truth.csv"), newline="", encoding="utf-8") as handle:
        return {row["payment_id"]: row["expected_status"] for row in csv.DictReader(handle)}


def evaluate() -> dict:
    truth = _truth()
    started = time.perf_counter()
    results = reconcile()
    elapsed = time.perf_counter() - started
    predicted = {row.payment_id: row.status for row in results}
    pairs = [(truth[payment_id], predicted[payment_id]) for payment_id in truth if payment_id in predicted]
    correct = sum(expected == actual for expected, actual in pairs)
    expected_exceptions = {payment_id for payment_id, status in truth.items() if status != "MATCHED"}
    predicted_exceptions = {payment_id for payment_id, status in predicted.items() if status != "MATCHED"}
    false_matches = sum(expected != "MATCHED" and actual == "MATCHED" for expected, actual in pairs)
    false_exceptions = len(predicted_exceptions - expected_exceptions)
    matrix: dict[str, dict[str, int]] = defaultdict(Counter)
    for expected, actual in pairs:
        matrix[expected][actual] += 1
    return {
        "records": len(results),
        "reconciliation_accuracy": round(correct / len(pairs), 4) if pairs else 0.0,
        "automatic_match_rate": round(sum(row.status == "MATCHED" for row in results) / len(results), 4)
        if results else 0.0,
        "exception_detection_accuracy": round(
            sum((expected != "MATCHED") == (actual != "MATCHED") for expected, actual in pairs) / len(pairs), 4
        ) if pairs else 0.0,
        "false_match_rate": round(false_matches / len(expected_exceptions), 4) if expected_exceptions else 0.0,
        "false_exception_rate": round(false_exceptions / len(truth), 4) if truth else 0.0,
        "human_review_rate": round(sum(row.status != "MATCHED" for row in results) / len(results), 4)
        if results else 0.0,
        "processing_seconds": round(elapsed, 4),
        "throughput_records_per_second": round(len(results) / elapsed, 2) if elapsed else 0.0,
        "confusion_matrix": {expected: dict(actuals) for expected, actuals in matrix.items()},
        "status_counts": dict(Counter(predicted.values())),
    }


def main() -> None:
    report = evaluate()
    with open(os.path.join(DATA_DIR, "razorrecon_metrics.json"), "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()