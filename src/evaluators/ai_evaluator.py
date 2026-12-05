from __future__ import annotations

from src.models import VoiceCallAuditRequest

HIGH_RISK_CUES = {
    "threaten": 0.25,
    "harass": 0.30,
    "lawyer": 0.15,
    "regulator": 0.20,
    "scam": 0.25,
    "urgent": 0.10,
    "immediately": 0.10,
}


def evaluate_with_ai_signals(req: VoiceCallAuditRequest) -> tuple[float, list[str]]:
    """
    Combines deterministic nuance heuristics with a clean hook where an LLM/classifier
    scorer can be plugged in during production deployment.
    """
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
