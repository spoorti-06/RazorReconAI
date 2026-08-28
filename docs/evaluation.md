# RazorRecon AI Evaluation

## Dataset

The deterministic generator creates 5,000 captured INR payments with settlement, bank, refund, adjustment, and scenario truth records. Scenario labels are generated independently from the reconciliation implementation and cover missing rows, duplicates, delayed settlement, incorrect UTR, amount differences, refunds, partial settlement, ambiguous references, and unresolved credits.

## Commands

```powershell
py src/generate_razorrecon_data.py
py src/razorrecon_reconcile.py
py -m unittest discover -s tests -p "test_*.py" -v
```

## Measures

The reconciliation smoke output reports status counts from actual results. The tests compare every generated scenario in a reduced fixture against its expected status and verify that full-data execution processes all 5,000 payments.

Current implementation also exposes deterministic report functions for total payment value, settled and reconciled counts, exception exposure, fees, refunds, and status summaries.

## Interpretation

`MATCHED` is an automatic control result, not an AI prediction. Exceptions are intentionally over-routed when identifiers conflict or evidence is incomplete. The investigator confidence score describes explanation quality and never authorizes automatic closure of high-risk financial exceptions.

## Known Gaps

Production evaluation should add labeled historical cases, provider-specific timing distributions, false-match and false-exception matrices, latency/throughput measurements, and independent investigator-review labels.