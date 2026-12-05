from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from src.models import AuditResult, InvariantViolation


class SQLiteAuditStore:
    def __init__(self, db_path: str = "audits.db") -> None:
        self.db_path = db_path
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS audits (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    call_id TEXT NOT NULL,
                    tenant_id TEXT NOT NULL,
                    passed_invariants INTEGER NOT NULL,
                    ai_risk_score REAL NOT NULL,
                    ai_flags_json TEXT NOT NULL,
                    violations_json TEXT NOT NULL,
                    evaluation_time_ms REAL NOT NULL,
                    audited_at TEXT NOT NULL
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_audits_call_id ON audits(call_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_audits_tenant_id ON audits(tenant_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_audits_passed ON audits(passed_invariants)")

    def save(self, result: AuditResult, tenant_id: str = "default") -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO audits (
                    call_id, tenant_id, passed_invariants, ai_risk_score,
                    ai_flags_json, violations_json, evaluation_time_ms, audited_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    result.call_id,
                    tenant_id,
                    1 if result.passed_invariants else 0,
                    result.ai_risk_score,
                    json.dumps(result.ai_flags),
                    json.dumps([v.model_dump() for v in result.violations]),
                    result.evaluation_time_ms,
                    result.audited_at,
                ),
            )

    def save_many(self, items: list[tuple[AuditResult, str]]) -> None:
        if not items:
            return
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT INTO audits (
                    call_id, tenant_id, passed_invariants, ai_risk_score,
                    ai_flags_json, violations_json, evaluation_time_ms, audited_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        res.call_id,
                        tenant_id,
                        1 if res.passed_invariants else 0,
                        res.ai_risk_score,
                        json.dumps(res.ai_flags),
                        json.dumps([v.model_dump() for v in res.violations]),
                        res.evaluation_time_ms,
                        res.audited_at,
                    )
                    for res, tenant_id in items
                ],
            )

    def query(
        self,
        status: str = "ALL",
        min_risk: float = 0.0,
        search: str = "",
        limit: int = 100,
    ) -> list[dict]:
        clauses = ["ai_risk_score >= ?"]
        params: list[object] = [min_risk]

        if status.upper() == "PASS":
            clauses.append("passed_invariants = 1")
        elif status.upper() == "FAIL":
            clauses.append("passed_invariants = 0")

        if search.strip():
            like = f"%{search.strip()}%"
            clauses.append("(call_id LIKE ? OR tenant_id LIKE ?)")
            params.extend([like, like])

        sql = (
            f"SELECT call_id, tenant_id, passed_invariants, ai_risk_score, "
            f"ai_flags_json, violations_json, evaluation_time_ms, audited_at "
            f"FROM audits WHERE {' AND '.join(clauses)} ORDER BY id DESC LIMIT ?"
        )
        params.append(limit)

        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()

        records: list[dict] = []
        for r in rows:
            raw_violations = json.loads(r["violations_json"])
            violations = [InvariantViolation(**v).model_dump() for v in raw_violations]
            records.append(
                {
                    "call_id": r["call_id"],
                    "tenant_id": r["tenant_id"],
                    "passed_invariants": bool(r["passed_invariants"]),
                    "ai_risk_score": r["ai_risk_score"],
                    "ai_flags": json.loads(r["ai_flags_json"]),
                    "violations": violations,
                    "evaluation_time_ms": r["evaluation_time_ms"],
                    "audited_at": r["audited_at"],
                }
            )
        return records
