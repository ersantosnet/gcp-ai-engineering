# Cheatsheet 05 — Latency, Token FinOps, Prefix Caching & Tiered Model Routing

> **Scope:** Quantitative formulas and routing thresholds for optimizing Time-to-First-Token (TTFT), KV-cache discounts, and tiered Gemini 3 / 4 model selection.

---

## 1. KV-Cache Prefix Alignment & Cost Break-Even Math

- **Block Hashing Rule:** Inference engines cache KV states in contiguous **64-token blocks** (`block_i = hash(block_{i-1}, tokens_i)`).
- **The Timestamp Anti-Pattern:** Placing `current_time: 2026-10-21T02:15:01Z` or a random `request_id` in Block `0` invalidates **100%** of downstream KV blocks on every turn.
- **Canonical Prefix Order:**
  $$\text{Block } 0\text{..}N:\ \text{System Identity} \longrightarrow \text{Always-On Rules} \longrightarrow \text{Sorted Tool Schemas} \longrightarrow \text{Sorted Skill Index} \longrightarrow \text{Dynamic History and Timestamp}$$

| Caching Mode | Mechanism | Input Token Discount | When to Use |
| :--- | :--- | :---: | :--- |
| **Implicit Context Caching** | Automatic prefix block reuse across requests sharing a deterministic prefix |Up to **75%–90%** when prefix hits | Default for all multi-turn agent harnesses with static-prefix-first compilation. |
| **Explicit Context Caching (`CreateCachedContentConfig`)** | Pinned `CachedContent` resource with explicit `ttl` (e.g., `3600s`) | **90% cached token discount** + guaranteed residency | High-QPS shared knowledge bases (`>32k` tokens queried `>=4` times per TTL window). |

---

## 2. Tiered Model Routing Matrix (Gemini 3 / 4 Series)

| Tier | Model ID | Typical TTFT | Relative Cost | Ideal Workload Slice |
| :--- | :--- | :---: | :---: | :--- |
| **Tier 0 (Deterministic)** | Pure Python / SQL / Regex | `<2 ms` | **`$0.00`** | Intent regex matching, schema validation, math, idempotency checks. |
| **Tier 1 (High-Throughput Lite)** | `gemini-3.5-flash-lite` | `180–320 ms` | **`1.0x`** | Triage classification, log summarization, subagent file scouting, rubric pre-checks. |
| **Tier 2 (Workhorse Reasoning)** | `gemini-3.8-flash` | `350–650 ms` | **`3.0x`** | Standard coding tasks, tool calling, `SKILL.md` execution, DAG `Workflow` nodes. |
| **Tier 3 (Deep Frontier)** | `gemini-4-argon` | `900–2,200 ms` | **`15.0x`** | Complex multi-file architecture synthesis, subtle concurrency bugs, adversarial `verify()` judges. |
