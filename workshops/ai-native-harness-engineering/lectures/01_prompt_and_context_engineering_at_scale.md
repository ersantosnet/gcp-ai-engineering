# Lecture 01 — Prompt & Context Engineering at Scale for AI-Native Harnesses

> **Module Alignment:** [Module 01: Prompt & Context Systems](../01-prompt-and-context-systems/README.md) | **Cross-Link:** [learning/12-prompt-and-context-engineering](../../../learning/12-prompt-and-context-engineering/README.md)

---

## 1. From Ad-Hoc Prompt Strings to Compiled Context Systems

In toy scripts, a prompt is a single f-string. In a production AI-native harness (such as Google Antigravity or Gemini Enterprise Agent Platform), the prompt is a **compiled, KV-cache-aligned memory image** assembled from multiple independent subsystems:

1. **Immutable System Identity & Security Envelope**
2. **Active Workspace Rules (`AGENTS.md`, `.agents/rules/*.md` within the `20,000`-token budget)**
3. **Deterministically Sorted Tool Schemas & Lazy MCP Index**
4. **Deterministically Sorted Level-1 Agent Skill Metadata (`~40` tokens/skill)**
5. **Dynamic Conversation Trajectory, Compacted Summaries & Per-Turn Metadata**

---

## 2. The Physics of 64-Token Block KV Prefix Caching

Transformer prefill scales quadratically ($O(L^2)$) with prompt length $L$ unless the inference engine can reuse previously computed Key-Value (KV) tensors. Modern serving stacks hash tokens in contiguous **64-token blocks**:

$$H_i = \text{SHA256}\left(H_{i-1} \mathbin{\Vert} \text{tokens}[64i : 64(i+1)]\right)$$

### Why Dynamic Headers Destroy Prefix Caching
If an engineer places `Current Time: 2026-10-21T02:15:01Z` or a random `session_uuid` in **Block 0**, then $H_0$ changes on every turn. Because $H_i$ depends recursively on $H_{i-1}$, **every downstream block $H_1, H_2, \dots, H_N$ is invalidated**, dropping the KV-cache hit rate to `0.0%` and increasing TTFT by `5x–10x` and input token costs by up to `10x`.

---

## 3. Grammar-Constrained Decoding, Context Compaction & Taint Defense

- **Schema Enforcement (`response_schema`):** Constrained decoding masks invalid tokens at the logit layer so output JSON conforms `100%` to a Pydantic v2 schema—eliminating regex post-processing failures.
- **Compaction vs. Reversible Artifact Offloading:** Rolling summarization (`EventsCompactionConfig`) compresses old turns but is lossy; writing large tool outputs (`>4 KB`) to scratch/artifact files and keeping only a compact pointer (`file:///...#L1-L50`) in context is **100% lossless and reversible**.
- **Spotlighting & CaMeL Capability Taint Tracking:** Wrapping untrusted external text in cryptographic nonce delimiters and marking the session `tainted=True` allows deterministic `PreToolUse` hooks to block exfiltration-capable tools whenever untrusted data enters the context window.
