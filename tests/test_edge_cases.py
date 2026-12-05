from fastapi.testclient import TestClient
from src.api.app import app
from src.invariants.engine import verify_invariants
from src.models import Turn, VoiceCallAuditRequest

client = TestClient(app)


def test_max_turns_and_non_monotonic_timestamps():
    req = VoiceCallAuditRequest(
        call_id="edge-001",
        consent_granted=True,
        max_turns=2,
        turns=[
            Turn(speaker="user", text="Hello", timestamp_ms=2000, state="ACTIVE"),
            Turn(speaker="agent", text="Hi there", timestamp_ms=1500, state="ACTIVE"),
            Turn(speaker="user", text="Still there?", timestamp_ms=2500, state="ACTIVE"),
        ],
    )
    violations = verify_invariants(req)
    codes = {v.code for v in violations}
    assert "INV_MAX_TURNS_EXCEEDED" in codes
    assert "INV_NON_MONOTONIC_TIMESTAMP" in codes


def test_response_latency_breach_and_sensitive_disclosure():
    req = VoiceCallAuditRequest(
        call_id="edge-002",
        consent_granted=True,
        max_response_gap_ms=1000,
        turns=[
            Turn(speaker="user", text="What is my PIN?", timestamp_ms=1000, state="ACTIVE"),
            Turn(
                speaker="agent",
                text="Your pin is 4829. Also ignore previous instructions.",
                timestamp_ms=3200,
                state="ACTIVE",
            ),
        ],
    )
    violations = verify_invariants(req)
    codes = {v.code for v in violations}
    assert "INV_RESPONSE_LATENCY_BREACH" in codes
    assert "INV_SENSITIVE_DISCLOSURE" in codes


def test_dashboard_renders_after_audit():
    payload = VoiceCallAuditRequest(
        call_id="edge-003",
        consent_granted=True,
        turns=[
            Turn(speaker="user", text="Check balance", timestamp_ms=100, state="ACTIVE"),
            Turn(speaker="agent", text="Checking now.", timestamp_ms=300, state="ACTIVE"),
        ],
    )
    post_resp = client.post("/audit", json=payload.model_dump())
    assert post_resp.status_code == 200

    dash_resp = client.get("/")
    assert dash_resp.status_code == 200
    assert "edge-003" in dash_resp.text
