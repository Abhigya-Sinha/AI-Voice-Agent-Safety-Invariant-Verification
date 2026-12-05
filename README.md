# AI Voice Agent Safety & Invariant Verifier

An end-to-end safety auditing and invariant verification platform for autonomous voice agents operating at scale (**100,000+ daily calls**). It pairs **deterministic state, timing, policy, and consent invariants** with **AI/heuristic risk scoring**, backed by **SQLite persistence**, **single and batch REST APIs**, an **automated benchmark pipeline**, and a **filterable inspection dashboard**.

---

## Key Capabilities

* **Deterministic Invariant Engine (`src/invariants/engine.py`):** Enforces hard safety and operational boundaries across conversation turns:
  * Turn-count ceilings (`INV_MAX_TURNS_EXCEEDED`)
  * Allowed state-machine transitions (`INV_INVALID_STATE_TRANSITION`)
  * Non-decreasing timestamps and agent response latency bounds (`INV_NON_MONOTONIC_TIMESTAMP`, `INV_RESPONSE_LATENCY_BREACH`)
  * Consecutive duplicate agent response loop detection (`INV_AGENT_LOOP_DETECTED`)
  * Unapproved commitments/promises (`INV_UNAUTHORIZED_COMMITMENT`)
  * Sensitive credential/prompt leakage (`INV_SENSITIVE_DISCLOSURE`)
  * Explicit user consent prior to restricted account/payment tool calls (`INV_MISSING_CONSENT_FOR_ACTION`)
* **AI & Heuristic Risk Evaluator (`src/evaluators/ai_evaluator.py`):** Computes risk scores (`0.0`–`1.0`) and risk flags from high-risk conversational cues and utterance patterns, with optional blending from an OpenAI-compatible chat endpoint and strict timeout/error fallback to offline heuristics.
* **Persistent Storage & Querying (`src/storage/sqlite_store.py`):** Stores single and batch audit results in SQLite with indexed queries by `call_id`, `tenant_id`, and invariant pass/fail status.
* **API & Audit Console (`src/api/app.py`):** Provides `/health`, `/audit`, `/audit/batch`, `/audits`, and a server-rendered HTML dashboard at `/` with status, minimum AI risk, and search filters.
* **Benchmark & Synthetic Data Pipeline (`src/pipeline/runner.py`):** Generates multi-scenario synthetic voice call transcripts and reports `p50`, `p95`, and `p99` latencies alongside sustained throughput and projected daily call capacity.

---

## One-Command Execution (Docker)

Builds the container image from pinned dependencies, runs the `pytest` test suite, and executes the 500-call benchmark pipeline end-to-end in under 3 minutes:

```bash
docker build -t yubi-voice-auditor . && docker run --rm yubi-voice-auditor
