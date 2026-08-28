# AI Reconciliation & Categorization Agent

![Dashboard demo](assets/demo.gif)

A small, runnable AI system for the messy reality of consumer-brand finance:
take the raw exports a brand actually has — a bank feed, Shopify / Amazon /
Stripe payouts, a QuickBooks-style P&L export, a payroll register — **categorize
every transaction, reconcile each deposit to the payout that produced it, and
produce an auditable income statement.**

It is built around one opinion:

> **The LLM proposes; deterministic code disposes.**
> The model only makes *judgments* (what category is this transaction?).
> Every *number* — netting fees, matching deposits, summing the P&L — is plain,
> auditable Python. A mis-categorization is a labelling error the evaluation
> catches; a hallucinated number silently corrupts the books. So numbers never
> go near the model.

This is a case-study project, not a product. Its goal is to show how I'd
approach AI on top of real, messy financial data — including the part most demos
skip: **measuring whether the output is actually correct.**

---

## Quickstart

```bash
pip install -r requirements.txt

python src/generate_data.py     # 1. synthesize messy financial data + ground truth
python src/knowledge_base.py    # 2. build the accounting KB (from the SAME source as the data)
python src/reconcile.py         # 3. deterministic deposit↔payout reconciliation
python src/evaluate.py          # 4. accuracy + RAG ablation + reconciliation eval
python src/evaluate_kb.py       # 5. knowledge-base RAG lift (accuracy + citation coverage)
 # RazorRecon AI

 ## AI Finance Controller for Payment & Settlement Reconciliation

 RazorRecon AI is an independent finance-operations prototype that reconciles payment transactions, settlement records, bank credits, refunds, fees, taxes, and adjustments. It detects exceptions, explains them with evidence, routes risky cases to human review, and records workflow actions in an append-only audit log.

 > This is an independent project built using synthetic/test data and publicly documented payment/settlement concepts. It is not an official Razorpay product.

 ## Design Principles

 - Python owns all arithmetic, totals, matching, tolerances, and statuses.
 - AI explains deterministic exceptions and recommends investigation steps.
 - Unsupported evidence is never invented.
 - High-risk exceptions require human review even when AI confidence is high.
 - The system runs offline with synthetic data and no API key.

 ## Workflow

 ```text
 Payment -> Settlement -> Bank transaction -> Deterministic reconciliation
            -> MATCHED / exception -> AI investigation -> Human review -> Audit trail
 ```

 Expected settlement net is calculated as:

 ```text
 gross - fee - tax - refunds + adjustments
 ```

 ## Features

 - Deterministic generator for 5,000 INR payment records.
 - Synthetic refunds, adjustments, settlement delays, duplicate rows, missing rows, incorrect UTRs, partial settlements, ambiguous references, and amount mismatches.
 - Payment-to-settlement-to-bank matching with structured evidence.
 - Exception Investigator with confidence and review routing.
 - File-backed review queue and append-only JSONL audit events.
 - Streamlit finance-controller dashboard.
 - Deterministic Ask Finance queries.
 - Datasource interfaces for future provider/test-mode adapters.
 - Automated tests for reconciliation, investigation, review workflow, reports, and dashboard queries.

 ## Structure

 ```text
 src/
    generate_razorrecon_data.py  synthetic INR data
    razorrecon_reconcile.py      deterministic reconciliation
    investigator.py              evidence-grounded explanations
    review_queue.py              human workflow state
    audit.py                     append-only audit events
    reports.py                   deterministic finance reports
    data_sources.py              adapter interfaces
    evaluate_razorrecon.py       metrics and confusion matrix
    razorrecon_app.py            Streamlit controller dashboard
    model.py                     optional OpenAI/offline model boundary

 data/
    payments.csv, settlements.csv, bank_transactions.csv
    refunds.csv, adjustments.csv, razorrecon_truth.csv

 tests/                         automated tests
 docs/                          architecture and evaluation notes
 ```

 ## Installation and Run

 Use Python 3.10 or newer:

 ```powershell
 py -m pip install -r requirements.txt
 py src/generate_razorrecon_data.py
 py src/razorrecon_reconcile.py
 py src/evaluate_razorrecon.py
 py -m unittest discover -s tests -p "test_*.py" -v
 py -m streamlit run src/razorrecon_app.py
 ```

 The dashboard opens at `http://localhost:8501`.

 ## Dashboard Views

 Overview, Payments, Settlements, Reconciliation, Exceptions, AI Investigator, Finance Reports, Audit Trail, and Ask Finance are available from the sidebar. Reconciliation and exception tables support filtering and CSV export. Review actions require a reason and are recorded in `data/audit.jsonl`.

 ## Evaluation

 `evaluate_razorrecon.py` compares actual classifications against generated truth and writes `data/razorrecon_metrics.json`. It reports reconciliation accuracy, automatic match rate, exception detection accuracy, false-match rate, false-exception rate, human-review rate, processing time, throughput, confusion matrix, and status counts.

 The generator is deterministic and the settlement formula is verified using `Decimal`. The generated data intentionally contains failure cases, so exceptions are expected rather than treated as application errors.

 ## Safety and Limitations

 - The default investigator is deterministic and offline; an optional LLM provider can be added behind the model boundary.
 - The dashboard uses CSV files and a JSON review store, not a production database.
 - Provider-specific timing and tolerance policies require tuning for real deployments.
 - No live Razorpay credentials or private data are used.
 - `PaymentDataSource`, `SettlementDataSource`, and `BankDataSource` provide extension points for future adapters.

 See [docs/architecture.md](docs/architecture.md) and [docs/evaluation.md](docs/evaluation.md) for more detail.
## How the RAG layer scales further
