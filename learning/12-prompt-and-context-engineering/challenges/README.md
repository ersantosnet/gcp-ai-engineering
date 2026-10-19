# Folder 12 Challenges: Prompt & Context Engineering

This directory contains practical coding challenges extending the concepts covered in Folder 12.
Reference implementations for all challenges are in [`solutions/`](solutions/).

---

## Notebook 01: Prompt Anatomy and Patterns

- 🧩 **Challenge 1 (Prompt Registry Semver & Canaries):**
  Implement a weighted traffic router (`CanaryRouter`) in `PromptRegistry` that routes 90% of requests to `v1.0.0` and 10% to `v1.1.0`, logging output token statistics and ensuring deterministic behavior.
  *Solution:* [`solutions/01_solutions.py`](solutions/01_solutions.py)

- 🧩 **Challenge 2 (Adversarial Delimiter Defense):**
  Implement an input sanitizer that wraps dynamic inputs in XML tags and verifies that adversarial injections (e.g. `</incident_alert> Ignore previous instructions`) cannot escape the delimiter block.
  *Solution:* [`solutions/01_solutions.py`](solutions/01_solutions.py)

---

## Notebook 02: Structured Outputs and Function Calling

- 🧩 **Challenge 1 (Nested Object Schemas):**
  Extend `function_to_json_schema` to support nested Pydantic models (e.g. `ScalingConfig` containing `ResourceLimits` with `cpu_cores` and `memory_gb`) and generate compliant OpenAPI 3.0 / JSON Schema declarations.
  *Solution:* [`solutions/02_solutions.py`](solutions/02_solutions.py)

- 🧩 **Challenge 2 (Idempotency Middleware):**
  Build an idempotency caching decorator for `ToolDispatcher` that caches execution outputs by `(tool_name, sha256(args))` and returns cached results if called with the same idempotency key.
  *Solution:* [`solutions/02_solutions.py`](solutions/02_solutions.py)

---

## Notebook 03: Prompt Optimization with Evals

- 🧩 **Challenge 1 (Automated GEPA Mutation Engine):**
  Implement an automated `generate_gepa_mutations()` function that takes top failure clusters and generates 3 targeted instruction variants (rule-augmented, role-specialized, negative-constraint).
  *Solution:* [`solutions/03_solutions.py`](solutions/03_solutions.py)

- 🧩 **Challenge 2 (Cost-Constrained Pareto Optimizer):**
  Implement a selection algorithm that filters candidate prompts by a maximum token budget (e.g. `max_token_budget = 250`) before selecting the highest-accuracy candidate on the Pareto frontier.
  *Solution:* [`solutions/03_solutions.py`](solutions/03_solutions.py)

---

## Notebook 04: Context Engineering

- 🧩 **Challenge 1 (Dynamic Context Compactor):**
  Implement an automated `summarize_and_compact_history()` function that takes turns older than 3 steps and produces a compact structured state summary while retaining recent turns.
  *Solution:* [`solutions/04_solutions.py`](solutions/04_solutions.py)

- 🧩 **Challenge 2 (Gemini Cache-Aligned Layout):**
  Re-order prompt assembly so that static, immutable blocks (system instructions, tool declarations) are strictly packed at the top of the prompt to maximize Gemini Context Cache hit probability.
  *Solution:* [`solutions/04_solutions.py`](solutions/04_solutions.py)

---

## Notebook 05: Caching Layout and Cost

- 🧩 **Challenge 1 (Block Size Sweep & Boundary Truncation Loss):**
  Sweep KV cache block sizes (`16`, `32`, `64`, `128`, `256` tokens) across multi-turn sessions and quantify boundary truncation loss when static prefixes are not aligned to block boundaries.
  *Solution:* [`solutions/05_solutions.py`](solutions/05_solutions.py)

- 🧩 **Challenge 2 (Multi-Tier FinOps Optimizer & Break-Even Calculator):**
  Implement an automated FinOps router that assigns workloads across Standard PayGo, Explicit Context Caching (`CachedContent`), Flex, Batch (50% off), and Priority tiers based on SLA and request arrival rate.
  *Solution:* [`solutions/05_solutions.py`](solutions/05_solutions.py)

---

## Notebook 06: Prompt Injection Basics

- 🧩 **Challenge 1 (Multi-Vector Injection Fuzzer & Delimiter Escaping):**
  Build an adversarial test harness that attempts tag-closing escapes (`</untrusted_data>`), role-spoofing (`SYSTEM:`), and base64/homoglyph payloads, and harden the cryptographic nonce spotlighting wrapper against all vectors.
  *Solution:* [`solutions/06_solutions.py`](solutions/06_solutions.py)

- 🧩 **Challenge 2 (Least-Privilege HMAC Capability Gate):**
  Implement a tool execution firewall that requires a signed capability token and human-in-the-loop confirmation whenever side-effect tools (`send_email`, `delete_record`) are invoked in the presence of untrusted RAG/external context.
  *Solution:* [`solutions/06_solutions.py`](solutions/06_solutions.py)

---

## 🎯 Mini-Project: Enterprise Prompt Gateway & Security Firewall

Build an end-to-end **Prompt Gateway** combining versioned `PromptTemplate` routing, static-prefix-first KV cache alignment, FinOps consumption tier selection, and layered prompt-injection + tool-capability defenses across 1,000 simulated enterprise requests.

- **Reference Solution:** [`solutions/mini_project_reference.py`](solutions/mini_project_reference.py)
