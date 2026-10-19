# Folder 18 Challenges: Guardrails, Security, and LLMOps

This directory contains practical coding challenges extending the defense-in-depth security architectures, OpenTelemetry tracing, and continuous LLMOps reliability controllers built across Folder 18. Reference solutions for all challenges are located in [`solutions/`](solutions/).

---

## Notebook 01: Threat Modeling for LLM Applications

- 🧩 **Challenge 1 (Architecture Graph Trust-Boundary Validator):**
  Implement an automated graph topology validator that inspects an arbitrary architecture and emits a machine-readable JSON violation report whenever an untrusted node crosses into a trusted zone without passing through an explicit guardrail or DMZ inspection barrier.
  *Solution:* [`solutions/01_solutions.py`](solutions/01_solutions.py)

- 🧩 **Challenge 2 (Bidirectional Markdown URL Sanitizer):**
  Build a Markdown link and image sanitizer that extracts all target URLs, validates their domains against an authorized allow-list, and scrubs high-entropy query parameters (e.g. session tokens, API keys) to prevent data exfiltration.
  *Solution:* [`solutions/01_solutions.py`](solutions/01_solutions.py)

---

## Notebook 02: Prompt Injection Lab

- 🧩 **Challenge 1 (Multi-Layer Recursive De-Obfuscator):**
  Build an automated de-obfuscation pipeline that strips zero-width Unicode characters and recursively unwraps nested Base64, Hexadecimal, and ROT13 encodings to expose concealed prompt injection payloads.
  *Solution:* [`solutions/02_solutions.py`](solutions/02_solutions.py)

- 🧩 **Challenge 2 (Information-Flow Taint Tracker):**
  Implement an end-to-end token-level taint tracker across multi-turn agent conversations that prevents tainted, untrusted variables from flowing into raw SQL query formatting or dangerous system execution sinks.
  *Solution:* [`solutions/02_solutions.py`](solutions/02_solutions.py)

---

## Notebook 03: Guardrail Classifiers

- 🧩 **Challenge 1 (Optimal Constrained ROC Threshold Tuner):**
  Given calibrated prediction probabilities and binary ground-truth labels, implement an exact threshold search algorithm that discovers the optimal decision threshold $\tau^*$ maximizing True Positive Rate (TPR / Recall) subject to the strict constraint False Positive Rate $\le 0.02$.
  *Solution:* [`solutions/03_solutions.py`](solutions/03_solutions.py)

- 🧩 **Challenge 2 (Streaming Token Output Guardrail):**
  Build an asynchronous streaming token buffer that scans partial generations concurrently across chunk boundaries and emits an immediate abort signal upon detecting synthetic canary secrets or credit card PII.
  *Solution:* [`solutions/03_solutions.py`](solutions/03_solutions.py)

---

## Notebook 04: Observability with OpenTelemetry

- 🧩 **Challenge 1 (Latency-Budget SpanProcessor):**
  Implement an OpenTelemetry `SpanProcessor` that monitors hierarchical span execution times and attaches a warning event (`latency_budget_exceeded`) whenever any tool execution span consumes $> 50\%$ of the parent agent's total duration.
  *Solution:* [`solutions/04_solutions.py`](solutions/04_solutions.py)

- 🧩 **Challenge 2 (Asynchronous BatchSpanExporter with Backpressure Shedding):**
  Build a thread-safe `BatchSpanExporter` with a bounded buffer queue and drop-tail shedding to prevent telemetry overhead from impacting agent response latency under high traffic load.
  *Solution:* [`solutions/04_solutions.py`](solutions/04_solutions.py)

---

## Notebook 05: Production LLMOps Lifecycle

- 🧩 **Challenge 1 (Cumulative Sum [CUSUM] Continuous Drift Detector):**
  Implement an online CUSUM drift detector that tracks small, persistent slippages in serving error rates or latency across thousands of requests that a single-batch statistical test might miss.
  *Solution:* [`solutions/05_solutions.py`](solutions/05_solutions.py)

- 🧩 **Challenge 2 (DPO Preference Partitioner with Decontamination):**
  Build an automated dataset exporter that partitions curated preference pairs into Train (80%), Val (10%), and Test (10%) splits while enforcing strict lexical n-gram decontamination to isolate the golden holdout set.
  *Solution:* [`solutions/05_solutions.py`](solutions/05_solutions.py)

---

## 🎯 Mini-Project: Autonomous Guardrails & LLMOps Engine

Build an end-to-end **Autonomous Guardrails & LLMOps Engine** integrating:
1. **Input Security Guard:** Pre-execution inspection for prompt injection signatures and raw payment credentials.
2. **OpenTelemetry GenAI Span Tracer:** Hierarchical span tree with `gen_ai.operation.name` attributes and an active `PIIRedactionProcessor`.
3. **Canary & Rollback Engine:** 10% canary traffic routing with continuous two-proportion $z$-test monitoring that triggers automated rollback upon SLA breach.
4. **Covariate Drift Monitor:** Population Stability Index (PSI) calculation detecting prompt topic migration.
5. **Multi-Signal Feedback Flywheel:** Harvesting dense implicit user signals (prompt rephrasing, edit distances) alongside sparse explicit ratings to curate high-margin DPO preference pairs.

- **Reference Solution:** [`solutions/mini_project_reference.py`](solutions/mini_project_reference.py)
