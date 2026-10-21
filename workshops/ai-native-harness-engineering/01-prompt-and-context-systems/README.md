# 📦 Module 01 — Prompt & Context Systems for AI-Native Harnesses

> **Executive References:** [Synthesis Lecture](../lectures/01_prompt_and_context_engineering_at_scale.md) • [Architecture Blueprint](../architectures/01_ai_native_four_plane_stack_blueprint.md) • [Decision Matrix Cheatsheet](../cheatsheets/05_latency_cost_caching_and_model_routing_finops.md) • [Foundational Applied AI Track](../../../learning/12-prompt-and-context-engineering/README.md)

---

## 1. Module Overview & Architectural Flow

```mermaid
flowchart LR
    L1["01.1: System Prompts as Code & 64-Token KV P"] --> L2["01.2: Grammar-Constrained Outputs, Tool Sche"]
    L2 --> L3["01.3: Context Window Budgeting, Attention Ro"]
    L3 --> L4["01.4: Indirect Prompt Injection, Nonce Spotl"]
```

---

## 2. Sub-Module Lesson Catalog (`4` Runnable Lessons)

| Lesson | Directory | Core Engineering Build | Key Tradeoff Analyzed |
| :---: | :--- | :--- | :--- |
| **`01.1`** | [`01_system_prompts_as_code_and_kv_prefix_layout`](01_system_prompts_as_code_and_kv_prefix_layout/README.md) | Static-prefix-first prompt compilation (`Identity -> Rules -> Sorted Tools -> Sorted Skill Index -> Dynamic Turn`) and 64-token SHA-256 block KV-cache alignment. | Top-of-prompt dynamic timestamps (`0.0%` KV cache hit rate) vs. Static-Prefix-First layout (`>80%` KV cache hit rate & up to `90%` cached input token discount). |
| **`01.2`** | [`02_structured_outputs_tool_schemas_and_modes`](02_structured_outputs_tool_schemas_and_modes/README.md) | Pydantic v2 grammar-constrained decoding (`response_schema`), docstring engineering for tool selection, function-calling modes (`AUTO`, `ANY`, `NONE`, `VALIDATED`), and position-debiased rubric evaluation. | Fragile regex post-processing vs. grammar-constrained decoding (`100%` schema validity); single-order LLM judge bias vs. swap-debiased `(A,B) + (B,A)` consensus. |
| **`01.3`** | [`03_context_window_budgeting_rot_and_compaction`](03_context_window_budgeting_rot_and_compaction/README.md) | Decoupling authoritative state from active context projections, modeling lost-in-the-middle recall decay, and comparing rolling `EventsCompactionConfig` against reversible artifact pointer offloading. | Unbounded raw history (`O(L^2)` cost & attention rot) vs. lossy summarization (`EventsCompactionConfig`) vs. lossless artifact file pointers (`file:///...#L1-L50`). |
| **`01.4`** | [`04_prompt_injection_spotlighting_and_model_armor`](04_prompt_injection_spotlighting_and_model_armor/README.md) | Defending against indirect prompt injection in untrusted files/MCP payloads using cryptographic nonce spotlighting, CaMeL-style capability taint tracking, and Model Armor (`INSPECT_AND_BLOCK`, `FAIL_CLOSED`). | Soft system-prompt warnings (easily bypassed) vs. deterministic capability taint gates blocking side-effect tools when untrusted data enters the context. |

---

## 3. Running This Module Locally (`$0` Default `--dry-run`)

```bash
# Run all demo.py and solution.py scripts in Module 01
for d in 01-prompt-and-context-systems/*/; do
  ../.venv/bin/python "$d/demo.py" --dry-run
  ../.venv/bin/python "$d/solution.py"
done
```
