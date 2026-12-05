from __future__ import annotations

import os
import time
from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from src.evaluators.ai_evaluator import evaluate_with_ai_signals
from src.invariants.engine import verify_invariants
from src.models import AuditResult, VoiceCallAuditRequest
from src.storage.sqlite_store import SQLiteAuditStore

DB_PATH = os.getenv("AUDIT_DB_PATH", "audits.db")
app = FastAPI(title="Voice Agent Safety & Invariant Verifier", version="0.2.0")
store = SQLiteAuditStore(db_path=DB_PATH)


class BatchAuditRequest(BaseModel):
    calls: list[VoiceCallAuditRequest] = Field(min_length=1, max_length=1000)


def _evaluate_one(req: VoiceCallAuditRequest) -> AuditResult:
    start = time.perf_counter()
    violations = verify_invariants(req)
    ai_score, ai_flags = evaluate_with_ai_signals(req)
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    return AuditResult(
        call_id=req.call_id,
        passed_invariants=len(violations) == 0,
        ai_risk_score=ai_score,
        ai_flags=ai_flags,
        violations=violations,
        evaluation_time_ms=round(elapsed_ms, 3),
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "db_path": DB_PATH}


@app.post("/audit", response_model=AuditResult)
def audit_call(req: VoiceCallAuditRequest) -> AuditResult:
    result = _evaluate_one(req)
    store.save(result, tenant_id=req.tenant_id)
    return result


@app.post("/audit/batch", response_model=list[AuditResult])
def audit_batch(batch: BatchAuditRequest) -> list[AuditResult]:
    evaluated: list[tuple[AuditResult, str]] = []
    results: list[AuditResult] = []
    for req in batch.calls:
        res = _evaluate_one(req)
        results.append(res)
        evaluated.append((res, req.tenant_id))
    store.save_many(evaluated)
    return results


@app.get("/audits")
def list_audits(
    status: str = Query(default="ALL"),
    min_risk: float = Query(default=0.0, ge=0.0, le=1.0),
    search: str = Query(default=""),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[dict]:
    return store.query(status=status, min_risk=min_risk, search=search, limit=limit)


@app.get("/", response_class=HTMLResponse)
def dashboard(
    status: str = Query(default="ALL"),
    min_risk: float = Query(default=0.0, ge=0.0, le=1.0),
    search: str = Query(default=""),
) -> str:
    rows_data = store.query(status=status, min_risk=min_risk, search=search, limit=100)
    rows_html = "".join(
        f"<tr>"
        f"<td>{r['call_id']}</td>"
        f"<td>{r['tenant_id']}</td>"
        f"<td>{'PASS' if r['passed_invariants'] else 'FAIL'}</td>"
        f"<td>{r['ai_risk_score']:.2f}</td>"
        f"<td>{len(r['violations'])}</td>"
        f"<td>{', '.join(v['code'] for v in r['violations']) or '-'}</td>"
        f"<td>{r['evaluation_time_ms']:.2f} ms</td>"
        f"</tr>"
        for r in rows_data
    )

    sel_all = "selected" if status.upper() == "ALL" else ""
    sel_pass = "selected" if status.upper() == "PASS" else ""
    sel_fail = "selected" if status.upper() == "FAIL" else ""

    return f"""
    <html>
      <head><title>Voice Safety Audit Console</title></head>
      <body style="font-family: sans-serif; margin: 2rem;">
        <h2>AI Voice Agent Safety & Invariant Audit Dashboard</h2>
        <form method="get" action="/" style="margin-bottom: 1rem; display: flex; gap: 0.75rem; flex-wrap: wrap;">
          <label>
            Status:
            <select name="status">
              <option value="ALL" {sel_all}>ALL</option>
              <option value="PASS" {sel_pass}>PASS</option>
              <option value="FAIL" {sel_fail}>FAIL</option>
            </select>
          </label>
          <label>
            Min AI Risk:
            <input type="number" step="0.05" min="0" max="1" name="min_risk" value="{min_risk}" style="width: 5rem;" />
          </label>
          <label>
            Search Call/Tenant:
            <input type="text" name="search" value="{search}" placeholder="e.g. call-002 or tenant-1" />
          </label>
          <button type="submit">Apply Filters</button>
          <a href="/">Reset</a>
        </form>
        <p>Matching records: <strong>{len(rows_data)}</strong></p>
        <table border="1" cellpadding="8" cellspacing="0">
          <thead>
            <tr>
              <th>Call ID</th><th>Tenant</th><th>Invariants</th><th>AI Risk</th>
              <th>Violations</th><th>Violation Codes</th><th>Latency</th>
            </tr>
          </thead>
          <tbody>
            {rows_html or "<tr><td colspan='7'>No matching audit records found.</td></tr>"}
          </tbody>
        </table>
      </body>
    </html>
    """
