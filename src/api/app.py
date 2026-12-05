from __future__ import annotations

import time
from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from src.evaluators.ai_evaluator import evaluate_with_ai_signals
from src.invariants.engine import verify_invariants
from src.models import AuditResult, VoiceCallAuditRequest

app = FastAPI(title="Voice Agent Safety & Invariant Verifier", version="0.1.0")
RECENT_AUDITS: list[AuditResult] = []


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/audit", response_model=AuditResult)
def audit_call(req: VoiceCallAuditRequest) -> AuditResult:
    start = time.perf_counter()
    violations = verify_invariants(req)
    ai_score, ai_flags = evaluate_with_ai_signals(req)
    elapsed_ms = (time.perf_counter() - start) * 1000.0

    result = AuditResult(
        call_id=req.call_id,
        passed_invariants=len(violations) == 0,
        ai_risk_score=ai_score,
        ai_flags=ai_flags,
        violations=violations,
        evaluation_time_ms=round(elapsed_ms, 3),
    )
    RECENT_AUDITS.append(result)
    if len(RECENT_AUDITS) > 200:
        RECENT_AUDITS.pop(0)
    return result


@app.get("/", response_class=HTMLResponse)
def dashboard() -> str:
    rows = "".join(
        f"<tr><td>{a.call_id}</td><td>{'PASS' if a.passed_invariants else 'FAIL'}</td>"
        f"<td>{a.ai_risk_score}</td><td>{len(a.violations)}</td><td>{a.evaluation_time_ms:.2f} ms</td></tr>"
        for a in reversed(RECENT_AUDITS)
    )
    return f"""
    <html>
      <head><title>Voice Safety Audit Console</title></head>
      <body style="font-family: sans-serif; margin: 2rem;">
        <h2>AI Voice Agent Safety & Invariant Audit Dashboard</h2>
        <p>Audited calls in buffer: <strong>{len(RECENT_AUDITS)}</strong></p>
        <table border="1" cellpadding="8" cellspacing="0">
          <thead>
            <tr><th>Call ID</th><th>Invariants</th><th>AI Risk</th><th>Violations</th><th>Latency</th></tr>
          </thead>
          <tbody>{rows or "<tr><td colspan='5'>No calls audited yet. POST /audit to test.</td></tr>"}</tbody>
        </table>
      </body>
    </html>
    """
