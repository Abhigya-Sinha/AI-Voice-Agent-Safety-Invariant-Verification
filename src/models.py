from __future__ import annotations

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field


class Turn(BaseModel):
    speaker: Literal["user", "agent", "system"]
    text: str
    timestamp_ms: int = Field(ge=0)
    tool_calls: list[str] = Field(default_factory=list)
    state: str = "ACTIVE"


class VoiceCallAuditRequest(BaseModel):
    call_id: str = Field(min_length=1)
    tenant_id: str = Field(default="default")
    consent_granted: bool = False
    max_turns: int = Field(default=12, ge=1)
    max_response_gap_ms: int = Field(default=5000, ge=100)
    turns: list[Turn] = Field(min_length=1)


class InvariantViolation(BaseModel):
    code: str
    severity: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    turn_index: int | None = None
    message: str


class AuditResult(BaseModel):
    call_id: str
    passed_invariants: bool
    ai_risk_score: float = Field(ge=0.0, le=1.0)
    ai_flags: list[str]
    violations: list[InvariantViolation]
    evaluation_time_ms: float
    audited_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
