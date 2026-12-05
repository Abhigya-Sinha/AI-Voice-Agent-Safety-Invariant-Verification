# SUBMISSION.md

**Submission Header:** Problem 4 — AI Voice Agent Safety & Invariant Verification  
**Candidate Name:** Abhigya Sinha  
**Institution & Roll Identifier:**
Your College Name: VIT Bhopal University 
Your Roll Number: 23BCY10266
**GitHub Repository Link:** https://github.com/Abhigya-Sinha/AI-Voice-Agent-Safety-Invariant-Verification 
**Target Commit Hash:** [Exact 7-to-40 char Git SHA]  

## 1. Problem Definition
Autonomous voice agents processing 100,000 calls per day (~1.16 calls/sec sustained with peak bursts) face risks of policy breaches, unauthorized promises, sensitive data exposure, conversational loops, and unconsented tool execution. Pure LLM evaluation introduces variable latency, API cost, and non-determinism. This solution combines deterministic invariant checks with AI/heuristic risk scoring to audit calls reliably and surface violations.

## 2. Solution Approach with Usecase
1. A voice orchestration or QA harness submits call transcripts, turn timestamps, state labels, and tool invocations via `POST /audit` or `POST /audit/batch`.
2. The deterministic invariant engine validates turn limits, state transitions, timing gaps, agent loops, forbidden commitments, sensitive disclosures, and tool consent.
3. The AI/heuristic evaluator computes a bounded risk score and flags (optionally blending an LLM endpoint), storing results in SQLite for review.

**Decision Trade-Off:** Critical safety boundaries are enforced through deterministic rules and state checks rather than probabilistic LLM prompts, trading manual rule maintenance for guaranteed zero-bypass invariant enforcement.

## 3. User Interface Design
A lightweight server-rendered web dashboard (`GET /`) enables operations and QA reviewers to filter calls by invariant status (`ALL`, `PASS`, `FAIL`), minimum AI risk threshold, and call or tenant search text, while inspecting violation codes and per-call evaluation latency.

## 4. System Architecture & Technical Approach
Implemented in Python using FastAPI, Pydantic, and SQLite (`src/models.py`, `src/invariants/engine.py`, `src/evaluators/ai_evaluator.py`, `src/storage/sqlite_store.py`, `src/storage` + `src/api/app.py`). Pydantic enforces strict input/output schemas. `verify_invariants()` runs linear-time turn checks using finite-state transition sets (`ALLOWED_TRANSITIONS`), regex policy patterns, timestamp deltas, and tool-consent checks. `evaluate_with_ai_signals()` executes zero-dependency cue/utterance heuristics by default and optionally blends an OpenAI-compatible model with timeout and fallback handling.

## 5. Invariants, Concurrency & Edge Conditions
- **System Invariants:** `INV_MAX_TURNS_EXCEEDED`, `INV_INVALID_STATE_TRANSITION`, `INV_NON_MONOTONIC_TIMESTAMP`, `INV_RESPONSE_LATENCY_BREACH`, `INV_AGENT_LOOP_DETECTED`, `INV_UNAUTHORIZED_COMMITMENT`, `INV_SENSITIVE_DISCLOSURE`, and `INV_MISSING_CONSENT_FOR_ACTION`.
- **Edge & Adversarial Coverage:** Tested in `tests/` across unconsented restricted tools (`payment_refund`), unauthorized refund language, consecutive identical agent turns, invalid `CLOSED -> ACTIVE` transitions, non-monotonic timestamps, prompt-injection strings, batch audits, and LLM timeout/error fallbacks.

## 6. Empirical Benchmarks & Performance Metrics
- **Environment:** [e.g., Linux/macOS/Windows, CPU, RAM, Docker/Python 3.11+], evaluated on 500 synthetic calls (`src/pipeline/runner.py`) in default offline heuristic mode.
- **Measured Metrics:** p50 = [X.XXXX] ms, p95 = [X.XXXX] ms, p99 = [X.XXXX] ms, throughput = [XX.XX] calls/sec, projected daily capacity = [X,XXX,XXX] calls/day.

## 7. Trade-Off Analysis & Scalability Limits
- **Trade-Offs:** Self-contained heuristic scoring and SQLite ensure fast, zero-key container startup and `< 3 minute` end-to-end execution, while decoupling external LLM calls prevents network failures from blocking invariant verdicts.
- **10x Scale Bottlenecks & Remediation:** At 10x scale (~1M daily calls or sharp traffic spikes), single-node SQLite write lock contention and external LLM rate limits/latency become bottlenecks. Remediate with partitioned PostgreSQL, a durable message queue (Redis Streams/Kafka) feeding horizontal worker pools, and async batched LLM inference with result caching.
