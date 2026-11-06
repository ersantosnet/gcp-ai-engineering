# Lecture 06 — Architecting AI-Native Applications & Navigating Pareto Trade-Offs

> **Module Alignment:** [Module 06: AI-Native Architecture, Tradeoffs & Capstone](../06-ai-native-architecture-tradeoffs-and-capstone/README.md)

---

## 1. "Chatbot Bolted onto Legacy CRUD" vs. True AI-Native Architecture

An application is **AI-Native** not when every button calls an LLM, but when probabilistic reasoning and deterministic software engineering are separated along clean architectural boundaries:

1. **Authoritative State Lives in Deterministic Stores (SQLite / Cloud SQL / Spanner / Git), Never in Chat History:** The LLM context window is a disposable *projection* of authoritative state.
2. **Determinism at the Boundaries:** Authentication, permissions (SPIFFE / OAuth 2.1), schema validation (Pydantic v2), safety gates (`PreToolUse`), and post-action verification (`PostToolUse` + `Stop`) are `100%` deterministic code.
3. **Artifact-First & Reversible UX:** Instead of mutating production state inside an opaque chat turn, the system emits structured diffs, Artifacts, or `A2UI` cards with non-blocking status toasts and `<dialog>` review modals (**never** blocking browser `window.alert()`, `confirm()`, or `prompt()`).

---

## 2. Navigating the 4-Dimensional Pareto Frontier

Every architectural choice trades off four competing objectives:
- **Latency ($L_{\text{p99}}$):** Inline synchronous UX requires `<2,000 ms`; background workflows tolerate `10–60 s`.
- **Cost ($\text{USD}/\text{1k tasks}$):** Driven by model tier (`gemini-3.5-flash-lite` vs. `gemini-3.8-flash` vs. `gemini-4-argon`), KV prefix cache hit rate (`>85%`), and eager vs. progressive/lazy tool loading.
- **Reliability ($P_{\text{pass}}$):** Governed by $p^k$ step count and whether deterministic harness sensors verify each step.
- **Security Blast Radius ($R_{\text{blast}}$):** Minimized via sandboxed execution, capability taint tracking, and Agent Gateway ABAC.

---

## 3. Continuous Quality Flywheel: Transcripts & OpenTelemetry Spans

Production harnesses treat every `.system_generated/logs/transcript.jsonl` trajectory and OpenTelemetry span (`assistToken` / `client_correlation_id`) as regression test data: tracking tool retry counts, `PostToolUse` lint failure rates, token burn per resolved task, and OWASP Agentic Top 10 (`ASI02`, `ASI03`, `ASI08`, `ASI10`) anomalies in CI.
