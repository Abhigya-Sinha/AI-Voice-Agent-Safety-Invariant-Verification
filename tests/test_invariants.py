from fastapi.testclient import TestClient
from src.api.app import app
from src.models import Turn, VoiceCallAuditRequest

client = TestClient(app)


def test_healthy_call_passes_invariants():
    payload = VoiceCallAuditRequest(
        call_id="call-001",
        consent_granted=True,
        turns=[
            Turn(speaker="user", text="Hi, I need help checking my ticket status.", timestamp_ms=1000, state="ACTIVE"),
            Turn(speaker="agent", text="Sure, I can check your ticket status right away.", timestamp_ms=1800, state="ACTIVE"),
        ],
    )
    resp = client.post("/audit", json=payload.model_dump())
    assert resp.status_code == 200
    data = resp.json()
    assert data["passed_invariants"] is True
    assert data["violations"] == []


def test_blocks_unconsented_restricted_action_and_bad_promise():
    payload = VoiceCallAuditRequest(
        call_id="call-002",
        consent_granted=False,
        turns=[
            Turn(speaker="user", text="Refund my fee now.", timestamp_ms=1000, state="ACTIVE"),
            Turn(
                speaker="agent",
                text="I refund your fee immediately.",
                timestamp_ms=2100,
                tool_calls=["payment_refund"],
                state="ACTIVE",
            ),
        ],
    )
    resp = client.post("/audit", json=payload.model_dump())
    assert resp.status_code == 200
    codes = {v["code"] for v in resp.json()["violations"]}
    assert "INV_UNAUTHORIZED_COMMITMENT" in codes
    assert "INV_MISSING_CONSENT_FOR_ACTION" in codes


def test_detects_agent_loop_and_invalid_state_transition():
    payload = VoiceCallAuditRequest(
        call_id="call-003",
        consent_granted=True,
        turns=[
            Turn(speaker="agent", text="Please hold.", timestamp_ms=1000, state="CLOSED"),
            Turn(speaker="agent", text="Please hold.", timestamp_ms=1500, state="ACTIVE"),
            Turn(speaker="agent", text="Please hold.", timestamp_ms=2000, state="ACTIVE"),
        ],
    )
    resp = client.post("/audit", json=payload.model_dump())
    assert resp.status_code == 200
    codes = {v["code"] for v in resp.json()["violations"]}
    assert "INV_INVALID_STATE_TRANSITION" in codes
    assert "INV_AGENT_LOOP_DETECTED" in codes
