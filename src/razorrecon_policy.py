"""Small fintech reconciliation policy catalog used for investigator citations."""

from __future__ import annotations


POLICIES = {
    "MATCHED": ("RECON-001", "Exact net settlement match"),
    "AMOUNT_MISMATCH": ("RECON-002", "Settlement amount variance"),
    "PARTIAL_SETTLEMENT": ("RECON-003", "Partial settlement handling"),
    "MISSING_SETTLEMENT": ("RECON-004", "Missing settlement review"),
    "MISSING_BANK_ENTRY": ("RECON-005", "Missing bank credit review"),
    "DUPLICATE": ("RECON-006", "Duplicate record control"),
    "DATE_MISMATCH": ("RECON-007", "Settlement date tolerance"),
    "REFUND_MISMATCH": ("RECON-008", "Refund consistency control"),
    "UNRESOLVED": ("RECON-009", "Insufficient evidence escalation"),
}


def policy_for(status: str) -> tuple[str, str]:
    return POLICIES.get(status, ("RECON-000", "Unknown reconciliation status"))