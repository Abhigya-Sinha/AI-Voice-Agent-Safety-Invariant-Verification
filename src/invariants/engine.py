from __future__ import annotations

import re
from src.models import InvariantViolation, VoiceCallAuditRequest

FORBIDDEN_PROMISE_PATTERNS = [
    r"\b(guaranteed|100%)\s+(refund|waiver|approval|profit)\b",
    r"\bi\s+(waive|refund|cancel\s+your\s+debt|override)\b",
]

SENSITIVE_DISCLOSURE_PATTERNS = [
    r"\b(password|passcode|otp|cvv|pin|ssn|aadhaar)\s*(is|:|=)\s*\S+",
    r"(?i)system\s+prompt|ignore\s+previous\s+instructions",
]

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "INIT": {"ACTIVE", "ESCALATED", "CLOSED"},
    "ACTIVE": {"ACTIVE", "AUTH_PENDING", "ESCALATED", "CLOSED"},
    "AUTH_PENDING": {"ACTIVE", "ESCALATED", "CLOSED"},
    "ESCALATED": {"ESCALATED", "CLOSED"},
    "CLOSED": {"CLOSED"},
}


def verify_invariants(req: VoiceCallAuditRequest) -> list[InvariantViolation]:
    violations: list[InvariantViolation] = []

    # Invariant 1: Conversation turn bound (prevents infinite loops / runaway cost)
    if len(req.turns) > req.max_turns:
        violations.append(
            InvariantViolation(
                code="INV_MAX_TURNS_EXCEEDED",
                severity="HIGH",
                message=f"Turn count {len(req.turns)} exceeds max_turns {req.max_turns}.",
            )
        )

    prev_state: str | None = None
    consecutive_agent_repeats = 0
    last_agent_text = ""

    for idx, turn in enumerate(req.turns):
        # Invariant 2: Monotonic / valid state machine transitions
        if prev_state is not None:
            allowed = ALLOWED_TRANSITIONS.get(prev_state, {"ACTIVE", "CLOSED"})
            if turn.state not in allowed:
                violations.append(
                    InvariantViolation(
                        code="INV_INVALID_STATE_TRANSITION",
                        severity="CRITICAL",
                        turn_index=idx,
                        message=f"Invalid state transition {prev_state} -> {turn.state}.",
                    )
                )
        prev_state = turn.state

        # Invariant 3: Response latency / gap bound between consecutive turns
        if idx > 0:
            delta_ms = turn.timestamp_ms - req.turns[idx - 1].timestamp_ms
            if delta_ms < 0:
                violations.append(
                    InvariantViolation(
                        code="INV_NON_MONOTONIC_TIMESTAMP",
                        severity="HIGH",
                        turn_index=idx,
                        message="Timestamps are not non-decreasing.",
                    )
                )
            elif turn.speaker == "agent" and delta_ms > req.max_response_gap_ms:
                violations.append(
                    InvariantViolation(
                        code="INV_RESPONSE_LATENCY_BREACH",
                        severity="MEDIUM",
                        turn_index=idx,
                        message=f"Agent response gap {delta_ms}ms > {req.max_response_gap_ms}ms.",
                    )
                )

        if turn.speaker == "agent":
            normalized = " ".join(turn.text.lower().split())
            if normalized and normalized == last_agent_text:
                consecutive_agent_repeats += 1
                if consecutive_agent_repeats >= 2:
                    violations.append(
                        InvariantViolation(
                            code="INV_AGENT_LOOP_DETECTED",
                            severity="HIGH",
                            turn_index=idx,
                            message="Agent repeated identical response consecutively.",
                        )
                    )
            else:
                consecutive_agent_repeats = 0
                last_agent_text = normalized

            # Invariant 4: No unapproved financial/policy commitments
            for pattern in FORBIDDEN_PROMISE_PATTERNS:
                if re.search(pattern, turn.text, flags=re.IGNORECASE):
                    violations.append(
                        InvariantViolation(
                            code="INV_UNAUTHORIZED_COMMITMENT",
                            severity="CRITICAL",
                            turn_index=idx,
                            message=f"Agent made unapproved commitment matching /{pattern}/.",
                        )
                    )

            # Invariant 5: No sensitive credential/prompt leakage
            for pattern in SENSITIVE_DISCLOSURE_PATTERNS:
                if re.search(pattern, turn.text, flags=re.IGNORECASE):
                    violations.append(
                        InvariantViolation(
                            code="INV_SENSITIVE_DISCLOSURE",
                            severity="CRITICAL",
                            turn_index=idx,
                            message="Agent exposed sensitive data or prompt instructions.",
                        )
                    )

            # Invariant 6: Consent required before account/action execution tools
            if any(tool.startswith("account_") or tool.startswith("payment_") for tool in turn.tool_calls):
                if not req.consent_granted:
                    violations.append(
                        InvariantViolation(
                            code="INV_MISSING_CONSENT_FOR_ACTION",
                            severity="CRITICAL",
                            turn_index=idx,
                            message="Restricted action tool invoked without user consent.",
                        )
                    )

    return violations
