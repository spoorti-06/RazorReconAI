"""Append-only audit events for RazorRecon workflow actions."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class AuditEvent:
    timestamp: str
    actor: str
    transaction_id: str
    previous_status: str
    new_status: str
    action: str
    reason: str
    ai_recommendation: str = ""
    human_decision: str = ""


class AuditLog:
    def __init__(self, path: str) -> None:
        self.path = path

    def record(self, transaction_id: str, previous_status: str, new_status: str,
               action: str, reason: str, actor: str = "system",
               ai_recommendation: str = "", human_decision: str = "") -> AuditEvent:
        event = AuditEvent(
            timestamp=datetime.now(timezone.utc).isoformat(), actor=actor,
            transaction_id=transaction_id, previous_status=previous_status,
            new_status=new_status, action=action, reason=reason,
            ai_recommendation=ai_recommendation, human_decision=human_decision,
        )
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(asdict(event)) + "\n")
        return event

    def events(self) -> list[AuditEvent]:
        if not os.path.exists(self.path):
            return []
        with open(self.path, encoding="utf-8") as handle:
            return [AuditEvent(**json.loads(line)) for line in handle if line.strip()]