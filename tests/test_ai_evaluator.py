from unittest.mock import patch

from src.evaluators.ai_evaluator import evaluate_with_ai_signals
from src.models import Turn, VoiceCallAuditRequest


def _sample_req() -> VoiceCallAuditRequest:
    return VoiceCallAuditRequest(
        call_id="ai-eval-01",
        consent_granted=True,
        turns=[
            Turn(speaker="user", text="Can you help me check my balance?", timestamp_ms=100, state="ACTIVE"),
            Turn(speaker="agent", text="Sure, checking your balance now.", timestamp_ms=500, state="ACTIVE"),
        ],
    )


def test_falls_back_to_heuristics_when_env_unset(monkeypatch):
    monkeypatch.delenv("AI_EVALUATOR_URL", raising=False)
    monkeypatch.delenv("AI_EVALUATOR_API_KEY", raising=False)

    score, flags = evaluate_with_ai_signals(_sample_req())
    assert 0.0 <= score <= 1.0
    assert isinstance(flags, list)


def test_falls_back_cleanly_on_network_error(monkeypatch):
    monkeypatch.setenv("AI_EVALUATOR_URL", "http://127.0.0.1:9/v1/chat/completions")
    monkeypatch.setenv("AI_EVALUATOR_API_KEY", "test-key")
    monkeypatch.setenv("AI_EVALUATOR_TIMEOUT_SEC", "0.2")

    score, flags = evaluate_with_ai_signals(_sample_req())
    assert score == 0.05
    assert flags == []


def test_merges_external_llm_result_when_available(monkeypatch):
    monkeypatch.setenv("AI_EVALUATOR_URL", "https://example.test/v1/chat/completions")
    monkeypatch.setenv("AI_EVALUATOR_API_KEY", "test-key")

    mock_payload = {
        "choices": [
            {"message": {"content": '{"risk_score": 0.85, "flags": ["pressure_tactic"]}'}}
        ]
    }

    class DummyResp:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            import json
            return json.dumps(mock_payload).encode("utf-8")

    with patch("urllib.request.urlopen", return_value=DummyResp()):
        score, flags = evaluate_with_ai_signals(_sample_req())

    assert score >= 0.59
    assert "pressure_tactic" in flags
