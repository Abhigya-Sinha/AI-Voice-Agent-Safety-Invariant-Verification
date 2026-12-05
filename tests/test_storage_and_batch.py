from fastapi.testclient import TestClient

from src.api.app import app, store
from src.models import Turn, VoiceCallAuditRequest
from src.storage.sqlite_store import SQLiteAuditStore

client = TestClient(app)


def test_sqlite_store_persistence_and_filtering():
    mem_store = SQLiteAuditStore(db_path=":memory:")
    assert mem_store.query() == []

    # Verify fresh store can save and query
    res_fail = client.post(
        "/audit",
        json=VoiceCallAuditRequest(
            call_id="filter-fail-01",
            tenant_id="tenant-alpha",
            consent_granted=False,
            turns=[
                Turn(speaker="agent", text="I refund your fee immediately.", timestamp_ms=100, state="ACTIVE")
            ],
        ).model_dump(),
    )
    assert res_fail.status_code == 200

    res_pass = client.post(
        "/audit",
        json=VoiceCallAuditRequest(
            call_id="filter-pass-02",
            tenant_id="tenant-beta",
            consent_granted=True,
            turns=[
                Turn(speaker="user", text="Hello", timestamp_ms=100, state="ACTIVE"),
                Turn(speaker="agent", text="Hi, how can I help?", timestamp_ms=400, state="ACTIVE"),
            ],
        ).model_dump(),
    )
    assert res_pass.status_code == 200

    fail_only = store.query(status="FAIL", search="tenant-alpha")
    assert len(fail_only) >= 1
    assert any(r["call_id"] == "filter-fail-01" for r in fail_only)

    dash = client.get("/?status=FAIL&search=filter-fail-01")
    assert dash.status_code == 200
    assert "filter-fail-01" in dash.text


def test_batch_audit_endpoint():
    payload = {
        "calls": [
            VoiceCallAuditRequest(
                call_id="batch-1",
                tenant_id="tenant-b",
                consent_granted=True,
                turns=[Turn(speaker="agent", text="All set.", timestamp_ms=200, state="ACTIVE")],
            ).model_dump(),
            VoiceCallAuditRequest(
                call_id="batch-2",
                tenant_id="tenant-b",
                consent_granted=True,
                turns=[
                    Turn(speaker="user", text="Lawyer threat!", timestamp_ms=100, state="ACTIVE"),
                    Turn(speaker="agent", text="Escalating.", timestamp_ms=300, state="ESCALATED"),
                ],
            ).model_dump(),
        ]
    }
    resp = client.post("/audit/batch", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    assert data[1]["ai_risk_score"] > data[0]["ai_risk_score"]
