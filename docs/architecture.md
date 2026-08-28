# RazorRecon AI Architecture

## Data Flow

The system has four boundaries:

1. **Ingestion:** CSV adapters load payments, settlements, bank credits, refunds, and adjustments.
2. **Deterministic control:** `razorrecon_reconcile.py` normalizes values, calculates expected net, finds candidates, and assigns a status.
3. **AI explanation:** `investigator.py` turns status and evidence into a cause and recommendation. It cannot alter reconciliation values.
4. **Human operations:** `review_queue.py` records review state and `audit.py` appends every workflow event.

## Control Boundary

The authoritative formula is:

```text
expected_net = gross - fee - tax - refunds + adjustments
```

Money is represented as `Decimal` during reconciliation. A bank row must satisfy identifier and date-window rules before amount comparison. Ambiguous or unexplained cases are routed to review.

## Extension Point

`data_sources.py` defines `PaymentDataSource`, `SettlementDataSource`, and `BankDataSource`. The current CSV adapter is intentionally small; a test-mode provider adapter can be added without moving provider calls into the reconciliation engine.

## Operational State

Reconciliation results are derived from source data. Review items are persisted separately in `reviews.json`, while immutable-style audit events are appended to `audit.jsonl`. These local files are ignored by default because they are runtime state, not source data.