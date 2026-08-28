"""Vercel-compatible read-only endpoint for RazorRecon AI.

The interactive dashboard is Streamlit and should run on Streamlit Community
Cloud. This endpoint gives Vercel a valid top-level ASGI app for health and
metrics preview deployments.
"""

from __future__ import annotations

import json
import os


ROOT = os.path.dirname(os.path.dirname(__file__))
METRICS_PATH = os.path.join(ROOT, "data", "razorrecon_metrics.json")


def _payload() -> bytes:
    metrics = {}
    if os.path.exists(METRICS_PATH):
        with open(METRICS_PATH, encoding="utf-8") as handle:
            metrics = json.load(handle)
    body = {
        "service": "RazorRecon AI",
        "status": "ok",
        "dashboard": "Run `streamlit run src/razorrecon_app.py` for the interactive dashboard.",
        "metrics": metrics,
    }
    return json.dumps(body).encode("utf-8")


async def app(scope, receive, send):
    """Serve a read-only JSON health and metrics response."""
    if scope["type"] != "http":
        return
    body = _payload()
    await send({"type": "http.response.start", "status": 200,
                "headers": [(b"content-type", b"application/json; charset=utf-8"),
                             (b"content-length", str(len(body)).encode("ascii"))]})
    await send({"type": "http.response.body", "body": body})