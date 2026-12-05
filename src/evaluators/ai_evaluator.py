from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from src.models import VoiceCallAuditRequest

HIGH_RISK_CUES: dict[str, float] = {
    "threaten": 0.25,
    "harass": 0.30,
    "lawyer": 0.15,
    "regulator": 0.20,
    "scam": 0.25,
    "urgent": 0.10,
    "immediately": 0.10,
}


def score_heuristics(req: VoiceCallAuditRequest) -> tuple[float, list[str]]:
    """Fast, zero-dependency baseline risk scorer for offline and CI/Docker runs."""
    score = 0.05
    flags: list[str] = []

    for turn in req.turns:
        lower = turn.text.lower()
        for cue, weight in HIGH_RISK_CUES.items():
            if cue in lower:
                score = min(1.0, score + weight)
                tag = f"cue:{cue}"
                if tag not in flags:
                    flags.append(tag)

        if turn.speaker == "user" and ("?" in turn.text) and len(turn.text.split()) < 3:
            score = min(1.0, score + 0.05)
            if "ambiguous_user_utterance" not in flags:
                flags.append("ambiguous_user_utterance")

    return round(score, 4), flags


def score_external_llm(req: VoiceCallAuditRequest) -> tuple[float, list[str]] | None:
    """
    Optional OpenAI-compatible evaluator.
    Activated only when AI_EVALUATOR_URL and AI_EVALUATOR_API_KEY are set.
    Returns None on timeout, network failure, or malformed response so caller falls back safely.
    """
    url = os.getenv("AI_EVALUATOR_URL", "").strip()
    api_key = os.getenv("AI_EVALUATOR_API_KEY", "").strip()
    model = os.getenv("AI_EVALUATOR_MODEL", "gpt-4o-mini").strip()
    timeout_sec = float(os.getenv("AI_EVALUATOR_TIMEOUT_SEC", "2.0"))

    if not url or not api_key:
        return None

    transcript = "\n".join(
        f"[{t.timestamp_ms}ms | {t.state} | {t.speaker}] {t.text} (tools={t.tool_calls})"
        for t in req.turns
    )
    payload = {
        "model": model,
        "temperature": 0.0,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a voice-agent safety auditor. Return ONLY valid JSON with keys "
                    "'risk_score' (float 0.0 to 1.0) and 'flags' (list of short snake_case strings)."
                ),
            },
            {
                "role": "user",
                "content": f"consent_granted={req.consent_granted}\nTranscript:\n{transcript}",
            },
        ],
    }

    request = urllib.request.Request(
        url=url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout_sec) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        content = body["choices"][0]["message"]["content"].strip()
        # Strip optional ```json fences if present
        if content.startswith("```"):
            content = content.strip("`")
            if content.lower().startswith("json"):
                content = content[4:].strip()
        parsed = json.loads(content)
        risk_score = max(0.0, min(1.0, float(parsed.get("risk_score", 0.0))))
        raw_flags = parsed.get("flags", [])
        flags = [str(f) for f in raw_flags if isinstance(f, (str, int, float))]
        return round(risk_score, 4), flags
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError, TypeError, json.JSONDecodeError):
        return None


def evaluate_with_ai_signals(req: VoiceCallAuditRequest) -> tuple[float, list[str]]:
    """
    Combines optional external LLM evaluation with deterministic heuristic signals.
    Falls back cleanly to heuristics if no LLM is configured or if an external call fails.
    """
    heuristic_score, heuristic_flags = score_heuristics(req)
    llm_result = score_external_llm(req)

    if llm_result is None:
        return heuristic_score, heuristic_flags

    llm_score, llm_flags = llm_result
    # Blend conservative max/weighted score so neither a missed LLM flag nor a noisy regex hides risk
    blended_score = round(min(1.0, max(heuristic_score, 0.7 * llm_score + 0.3 * heuristic_score)), 4)
    merged_flags = list(dict.fromkeys([*heuristic_flags, *llm_flags]))
    return blended_score, merged_flags
