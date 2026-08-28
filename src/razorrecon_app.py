"""Streamlit dashboard for RazorRecon AI."""

from __future__ import annotations

import os
import sys

import pandas as pd
import streamlit as st

sys.path.insert(0, os.path.dirname(__file__))

from audit import AuditLog
from investigator import investigate
from razorrecon_reconcile import reconcile
from review_queue import ReviewQueue


DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
AUDIT_PATH = os.path.join(DATA_DIR, "audit.jsonl")
REVIEW_PATH = os.path.join(DATA_DIR, "reviews.json")
STATUS_OPTIONS = [
    "MATCHED", "AMOUNT_MISMATCH", "MISSING_SETTLEMENT", "MISSING_BANK_ENTRY",
    "DUPLICATE", "DATE_MISMATCH", "REFUND_MISMATCH", "PARTIAL_SETTLEMENT", "UNRESOLVED",
]


st.set_page_config(page_title="RazorRecon AI", page_icon="₹", layout="wide")


@st.cache_data(show_spinner="Reconciling payment flows...")
def load_reconciliation() -> pd.DataFrame:
    return pd.DataFrame([row.as_dict() for row in load_results()])


@st.cache_resource(show_spinner="Loading reconciliation controls...")
def load_results():
    return reconcile()


def inr(value: float) -> str:
    value = float(value or 0)
    if abs(value) >= 10000000:
        return f"₹{value / 10000000:.2f}Cr"
    if abs(value) >= 100000:
        return f"₹{value / 100000:.2f}L"
    return f"₹{value:,.0f}"


def add_investigations(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.copy()
    frame["investigation"] = [
        investigate(row).as_dict() for row in load_results()
        if row.payment_id in set(frame["payment_id"])
    ]
    return frame


def finance_answer(question: str, all_rows: pd.DataFrame, exception_rows: pd.DataFrame) -> str:
    """Answer common finance questions from deterministic dataframe aggregates."""
    query = question.lower()
    if "unresolved" in query:
        total = exception_rows["difference_num"].abs().sum()
        return f"Unresolved exception exposure is {inr(total)}, calculated from reconciliation differences."
    if "fee" in query:
        fees = pd.to_numeric(pd.read_csv(os.path.join(DATA_DIR, "settlements.csv"))["fee"]).sum()
        return f"Recorded settlement fees total {inr(fees)}."
    if "how many" in query and ("settlement" in query or "exception" in query):
        return f"There are {len(exception_rows):,} payment flows requiring exception handling."
    if "high-value" in query or "high value" in query:
        top = exception_rows.nlargest(5, "expected_net_num")["payment_id"].tolist()
        return "Top exception payment IDs by expected settlement value: " + ", ".join(top)
    if "reason" in query or "mismatch" in query:
        counts = exception_rows["status"].value_counts().head(5).to_dict()
        return "Top reconciliation statuses: " + ", ".join(f"{key} ({value:,})" for key, value in counts.items())
    return f"The current dataset contains {len(all_rows):,} payment flows and {len(exception_rows):,} exceptions."


df = load_reconciliation()
payments_table = pd.read_csv(os.path.join(DATA_DIR, "payments.csv"))
df = df.merge(payments_table[["payment_id", "merchant_id", "payment_method", "created_at"]],
              on="payment_id", how="left")
df["expected_net_num"] = pd.to_numeric(df["expected_net"], errors="coerce")
df["difference_num"] = pd.to_numeric(df["difference"], errors="coerce")
df["amount_num"] = pd.to_numeric(df["gross_amount"], errors="coerce")
exceptions = df[df["status"] != "MATCHED"].copy()

st.sidebar.title("RazorRecon AI")
st.sidebar.caption("AI Finance Controller")
page = st.sidebar.radio("Navigate", [
    "Overview", "Payments", "Settlements", "Reconciliation", "Exceptions",
    "AI Investigator", "Finance Reports", "Audit Trail", "Ask Finance",
])
st.sidebar.caption("Independent project using synthetic data and public payment concepts.")

st.title(page)
st.caption("Deterministic financial controls with evidence-grounded investigation")

if page == "Overview":
    total_payments = len(df)
    total_value = df["amount_num"].sum()
    settled = int(df["settlement_id"].notna().sum())
    matched = int((df["status"] == "MATCHED").sum())
    unresolved = exceptions["difference_num"].abs().sum()
    review_queue = ReviewQueue(REVIEW_PATH, AuditLog(AUDIT_PATH))
    auto_rate = matched / total_payments if total_payments else 0
    cards = st.columns(4)
    cards[0].metric("Total payments", f"{total_payments:,}")
    cards[1].metric("Payment value", inr(total_value))
    cards[2].metric("Reconciliation rate", f"{matched / settled:.1%}" if settled else "0.0%")
    cards[3].metric("Exceptions", f"{len(exceptions):,}")
    cards2 = st.columns(4)
    cards2[0].metric("Total settled", f"{settled:,}")
    cards2[1].metric("Total reconciled", f"{matched:,}")
    cards2[2].metric("Unresolved amount", inr(unresolved))
    cards2[3].metric("Review queue", f"{len(review_queue.items):,}")
    st.subheader("Reconciliation status")
    st.bar_chart(df["status"].value_counts())
    st.subheader("Latest exceptions")
    st.dataframe(exceptions[["payment_id", "settlement_id", "bank_txn_id", "difference", "status"]].head(20),
                 width="stretch", hide_index=True)

elif page in {"Payments", "Settlements"}:
    filename = "payments.csv" if page == "Payments" else "settlements.csv"
    table = pd.read_csv(os.path.join(DATA_DIR, filename))
    st.dataframe(table, width="stretch", hide_index=True)
    st.download_button("Download CSV", table.to_csv(index=False), filename, "text/csv")

elif page == "Reconciliation":
    selected = st.multiselect("Status", STATUS_OPTIONS, default=STATUS_OPTIONS)
    filtered = df[df["status"].isin(selected)]
    methods = sorted(df["payment_method"].dropna().unique().tolist())
    merchants = sorted(df["merchant_id"].dropna().unique().tolist())
    selected_methods = st.multiselect("Payment method", methods, default=methods)
    selected_merchants = st.multiselect("Merchant", merchants, default=merchants)
    payment_dates = pd.to_datetime(df["created_at"]).dt.date
    date_range = st.date_input("Payment date", value=(payment_dates.min(), payment_dates.max()),
                               min_value=payment_dates.min(), max_value=payment_dates.max())
    amount_min = float(df["amount_num"].min()) if not df.empty else 0.0
    amount_max = float(df["amount_num"].max()) if not df.empty else 0.0
    selected_amounts = st.slider("Payment amount (INR)", amount_min, amount_max,
                                  (amount_min, amount_max))
    filtered = filtered[
        filtered["payment_method"].isin(selected_methods)
        & filtered["merchant_id"].isin(selected_merchants)
        & filtered["amount_num"].between(*selected_amounts)
    ]
    if isinstance(date_range, tuple) and len(date_range) == 2:
        filtered_dates = pd.to_datetime(filtered["created_at"]).dt.date
        filtered = filtered[filtered_dates.between(date_range[0], date_range[1])]
    st.write(f"Showing {len(filtered):,} of {len(df):,} payment flows")
    columns = ["payment_id", "order_id", "settlement_id", "bank_txn_id", "gross_amount",
               "fee", "refund_amount", "expected_net", "bank_amount", "difference", "status"]
    filtered = filtered.copy()
    filtered["confidence"] = filtered["status"].map({"MATCHED": 1.0}).fillna(0.0)
    columns.append("confidence")
    st.dataframe(filtered[columns], width="stretch", hide_index=True)
    st.download_button("Export reconciliation CSV", filtered[columns].to_csv(index=False),
                       "razorrecon_reconciliation.csv", "text/csv")

elif page == "Exceptions":
    selected = st.multiselect("Exception status", [status for status in STATUS_OPTIONS if status != "MATCHED"],
                              default=[status for status in STATUS_OPTIONS if status != "MATCHED"])
    filtered = exceptions[exceptions["status"].isin(selected)]
    exception_methods = sorted(exceptions["payment_method"].dropna().unique().tolist())
    selected_exception_methods = st.multiselect("Payment method", exception_methods,
                                                default=exception_methods)
    filtered = filtered[filtered["payment_method"].isin(selected_exception_methods)]
    st.dataframe(filtered[["payment_id", "order_id", "settlement_id", "bank_txn_id", "difference", "status"]],
                 width="stretch", hide_index=True)
    st.download_button("Export exceptions CSV", filtered.to_csv(index=False),
                       "razorrecon_exceptions.csv", "text/csv")
    if not filtered.empty:
        selected_id = st.selectbox("Exception to review", filtered["payment_id"].tolist())
        selected_result = next(row for row in load_results() if row.payment_id == selected_id)
        selected_decision = investigate(selected_result)
        queue = ReviewQueue(REVIEW_PATH, AuditLog(AUDIT_PATH))
        item = queue.items.get(f"EX-{selected_id.upper()}")
        if item is None:
            item = queue.add(selected_result, selected_decision)
        st.write(f"**AI explanation:** {item.ai_explanation}")
        st.write(f"**Recommendation:** {item.recommendation}")
        st.write(f"**Policy used:** {selected_decision.policy_id} - {selected_decision.policy_title}")
        reason = st.text_input("Reason for review action", key="review_reason")
        action = st.selectbox("Action", [
            "send_for_review", "approve_resolution", "reject_recommendation", "mark_resolved", "add_note",
        ])
        if st.button("Record action"):
            try:
                queue.action(item.exception_id, action, reason)
                st.success(f"Recorded {action} for {item.exception_id}")
            except (KeyError, ValueError) as error:
                st.error(str(error))

elif page == "AI Investigator":
    if exceptions.empty:
        st.success("No exceptions require investigation.")
    else:
        payment_id = st.selectbox("Select payment", exceptions["payment_id"].tolist())
        result = next(row for row in load_results() if row.payment_id == payment_id)
        decision = investigate(result)
        st.metric("Status", result.status)
        st.metric("AI confidence", f"{decision.confidence_score:.0%}")
        st.subheader("Investigation")
        st.write(decision.explanation)
        st.write("**Likely cause:**", decision.likely_cause)
        st.write("**Recommendation:**", decision.recommendation)
        st.write("**Policy used:**", f"{decision.policy_id} - {decision.policy_title}")
        st.write("**Human review required:**", "Yes" if decision.requires_human_review else "No")
        with st.expander("Evidence"):
            for item in decision.evidence:
                st.write(f"- {item}")

elif page == "Finance Reports":
    st.subheader("Exception breakdown")
    st.bar_chart(exceptions["status"].value_counts())
    st.subheader("Daily reconciliation volume")
    settlement_dates = pd.read_csv(os.path.join(DATA_DIR, "settlements.csv"))
    settlement_dates["settlement_date"] = pd.to_datetime(settlement_dates["settlement_date"])
    st.line_chart(settlement_dates.groupby("settlement_date").size())
    st.subheader("Fee summary")
    settlements = pd.read_csv(os.path.join(DATA_DIR, "settlements.csv"))
    st.metric("Total fees", inr(pd.to_numeric(settlements["fee"]).sum()))
    st.metric("Total refunds", inr(pd.to_numeric(settlements["refund_amount"]).sum()))

elif page == "Audit Trail":
    events = AuditLog(AUDIT_PATH).events()
    if events:
        st.dataframe(pd.DataFrame([event.__dict__ for event in events]), width="stretch", hide_index=True)
    else:
        st.info("No audit events have been recorded yet.")

elif page == "Ask Finance":
    question = st.text_input("Ask about reconciled payments", "How much money is unresolved?")
    if st.button("Ask Finance") and question.strip():
        answer = finance_answer(question, df, exceptions)
        st.subheader("Answer")
        st.write(answer)

