---
marp: true
theme: default
paginate: true
---

# Google ADK Agents CLI — Deck 01
## Spec-Driven Scaffolding, Open Agent Skills & The Quality Flywheel

- **Track:** Stage 4 — **TheLook Analyst** Production Lifecycle (`bigquery-public-data.thelook_ecommerce`)
- **Modules Covered:** M01 (`l01_1`–`l01_3`) & M02 (`l02_1`–`l02_3`)
- **Pinned Toolchain:** Python `3.12` · `uv` · `google-adk==2.15.0` · `google-agents-cli==1.15.0`
- **Author:** Eri Santos (`Apache-2.0`)

---

## Why Stage 4 Exists: The Production Lifecycle Gap

- Stages 1–3 built governed ADK agents; Stage 4 industrializes **how teams ship and evolve them**.
- Three recurring failure modes without a unified CLI assembly line:
  1. **Context bloat:** Loading full framework docs eagerly burns `24,500` tokens on every coding-assistant turn.
  2. **Boilerplate drift:** Hand-rolled Dockerfiles, Terraform roots, and CI pipelines diverge across repos.
  3. **Regression blindness:** Ad-hoc chat spot-checks hide multi-turn tool-use regressions until production.
- **Solution:** One committed `reference_app/` driven by `agents-cli==1.15.0` across Spec -> Prototype -> Eval -> GEPA -> Enhance -> Deploy -> Observe.

---

## Open Agent Skills (`agentskills.io`) & Progressive Disclosure Math

- `agents-cli setup` installs the CLI via `uv tool install` and injects Google Agent Skills via `npx skills` into `~/.agents/skills/` (or `--workspace`).
- **3-Tier Progressive Disclosure:**
  - **Level 1 (`~50` tok/skill):** YAML frontmatter loaded at startup (`7 × 50 = 350` tokens).
  - **Level 2 (`~3,500` tok):** Active `SKILL.md` body loaded only when a task matches.
  - **Level 3 (On demand):** Deep references and templates loaded only when cited.
- **Worked Token Math (`40` turns, `gemini-3.8-flash` @ `\$0.75/1M` input):**
  - Eager 7-skill load: `24,500 × 40 = 980,000` tokens (`\$0.735`).
  - Progressive Disclosure: `3,850 × 40 = 154,000` tokens (`\$0.1155`) -> **`84.3%` token savings**.

---

## Phase 0 Spec Gate & `agents-cli scaffold create --prototype`

- Write `.agents-cli-spec.md` before scaffolding: scope, BigQuery tools, active models, safety rules, and eval metrics.
- Scaffold a lightweight prototype first (`<= 26` chars, lowercase/digits/hyphens; do NOT `mkdir` first):

```bash
agents-cli scaffold create thelook-analyst \
  --prototype --region us-central1 --bq-analytics \
  --root-agent-name root_agent \
  --cloud-run-identity-default agent_identity
```

- **Global vs. Regional Split:** Set `GOOGLE_CLOUD_REGION=us-central1` for compute and `GOOGLE_CLOUD_LOCATION=global` for GA Gemini 3.x/4 (`Gemini(model=..., client_kwargs={"location": "global"})`).

---

## Single `reference_app/` & `agents-cli-manifest.yaml` Contract

- Unlike Stages 1–3, lessons `m01`–`m05` intentionally contain **zero per-lesson `agent.py` files**.
- Agent code lives once in `reference_app/`, while every lesson `demo.py` copies `reference_app/` to a temporary directory and runs real `agents-cli` commands (`--offline` validates layout/flags/schemas at `\$0.00`).
- `agents-cli-manifest.yaml` is the declarative source of truth read by `playground`, `run`, `eval`, `scaffold enhance`, and `deploy`:
  - Records `agent_directory`, `root_agent_name`, `deployment_target`, `region`, `session_type`, `bq_analytics`, `memory_bank`, `agent_gateway`, and identity defaults.

---

## The Inner Development Loop: `playground`, `run`, `lint`

- **Visual Trace Debugging:** `agents-cli playground --host 127.0.0.1 --port 8080` (always loopback for Cloudtop VS Code port forwarding; `--otel-to-cloud` optional).
- **Warm CLI Iterations (`agents-cli run --start-server`):**
  - Cold one-shot `agents-cli run`: `2.8s`/turn × `30` turns = `84.0s`.
  - Persistent `--start-server` (30-min idle auto-restart): `0.45s` warm reuse -> **`70.5s` saved** per session.
  - Supports remote smoke checks via `--url ... --mode [adk|a2a]`.
- **Zero-Cost Static Gate:** `agents-cli lint` runs `ruff check`, `ruff format --check`, `codespell`, `ty check`, and optional `--mypy`.

---

## The 5-Stage Quality Flywheel (`m02_quality_flywheel`)

1. **Define Golden + Synthesized Cases:** Hand-crafted `eval_cases` + `agents-cli eval dataset synthesize` multi-turn user simulation.
2. **Generate & Grade (`agents-cli eval run`):** Replay local `reference_app/` and grade via Vertex AI Eval Service with `--qps` and repeatable `--fail-under METRIC=SCORE`.
3. **Analyze Failure Clusters (`agents-cli eval analyze`):** Group failures into actionable taxonomies (`multi_turn_task_success_v1`, `multi_turn_tool_use_quality_v1`).
4. **Optimize with GEPA:** Evolve prompts (`eval optimize`) or prompts + `SkillToolset` skills (Python `GEPARootAgentOptimizer`).
5. **Compare & Gate (`agents-cli eval compare`):** Promote candidates only when regression diffs pass every threshold.

---

## Canonical `eval_cases` Schema & All 17 Built-In OOTB Metrics

- Root key is **`"eval_cases"`** (single-turn `"prompt"` or multi-turn N+1 `"agent_data"` ending on a user turn); config uses **`"metrics_to_run"`** + **`"custom_metrics"`**.
- **Exact 17 OOTB metrics (`agents-cli eval metric list`):**
  - **Multi-Turn (5):** `MULTI_TURN_TASK_SUCCESS`, `MULTI_TURN_TOOL_USE_QUALITY`, `MULTI_TURN_TRAJECTORY_QUALITY`, `MULTI_TURN_GENERAL_QUALITY`, `MULTI_TURN_TEXT_QUALITY`.
  - **Single-Turn (6):** `FINAL_RESPONSE_MATCH`, `FINAL_RESPONSE_QUALITY`, `FINAL_RESPONSE_REFERENCE_FREE`, `GENERAL_QUALITY`, `TEXT_QUALITY`, `TOOL_USE_QUALITY`.
  - **Factual & Safety (4):** `GROUNDING`, `HALLUCINATION`, `INSTRUCTION_FOLLOWING`, `SAFETY`.
  - **Multimodal (2):** `GECKO_TEXT2IMAGE`, `GECKO_TEXT2VIDEO`.

---

## Failure Clustering, Cloud Batch Eval & `--fail-under` Gates

- **`agents-cli==1.15.0` CI Gating:**

```bash
agents-cli eval run \
  --dataset tests/eval/datasets/thelook_eval.json \
  --config tests/eval/eval_config.yaml \
  --qps 10.0 --fail-under MULTI_TURN_TASK_SUCCESS=0.85 --fail-under SAFETY=0.95
```

- Exits with code `1` whenever any metric mean drops below its threshold — no custom glue script required.
- Use `agents-cli eval submit --resource-name ... --dataset ... --dest gs://...` + `eval results --run-id ...` for cloud-side batch evaluation over deployed Agent Runtimes.

---

## GEPA Optimization: CLI Prompt-Only vs. Python Full-Agent API

| Interface | ADK `2.15.0` Class | Mutable Targets | When to Use |
| :--- | :--- | :--- | :--- |
| **`agents-cli eval optimize`** | `GEPARootAgentPromptOptimizer` | `agent_prompt` only | Single-instruction root agent prompt refinement |
| **Python API (`google.adk.optimization`)** | `GEPARootAgentOptimizer` | `agent_prompt` + `skill_instructions:<name>` | Agents mounting `SkillToolset` domain skills |

- **Critical Model Override:** Both `GEPARootAgentPromptOptimizerConfig` and `GEPARootAgentOptimizerConfig` default to a legacy model unless **`optimizer_model="gemini-3.8-flash"`** is passed explicitly!
- Keep `train_dataset` and `validation_dataset` strictly disjoint to prevent prompt overfitting.

---

## Break-It Forensics & Evaluation Cost Guardrails

- **Worked Eval Cost (`20` TheLook cases × `3` turns, `gemini-3.8-flash` @ `\$0.75/\$3.75` per 1M):**
  - Inference (`1,800` in / `400` out × `60` turns): **`\$0.171`**.
  - 2 AutoRaters (`2,500` in / `300` out × `40` grades): **`\$0.120`**.
  - Total per full eval run: **`\$0.291`**.
- **GEPA Metric-Call Cap:** Setting `max_metric_calls=40` caps an optimization run around **`\$0.85`** vs. **`\$8.50`** at `400` calls.
- **Common Break-It Traps:** Legacy JSON keys, missing `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`, forgetting `--region us-central1` (CLI defaults to `us-east1`), or leaving `--start-server` running after teardown.

---

## Hands-On Lab Map (`l01_1`–`l02_3`) & Key Takeaways

- **M01 Labs:** `l01_1_skills_and_environment` -> `l01_2_spec_and_scaffold_prototype` -> `l01_3_development_inner_loop`
- **M02 Labs:** `l02_1_eval_datasets_and_metrics` -> `l02_2_eval_compare_and_synthesize` -> `l02_3_optimize_with_gepa`
- **Three Takeaways for Deck 01:**
  1. Progressive disclosure (`agentskills.io`) saves `84.3%` context tokens while keeping one `reference_app/` canonical.
  2. Pair all 17 verified OOTB metrics with deterministic `custom_metrics` and `--fail-under` exit gates.
  3. Set `optimizer_model="gemini-3.8-flash"` and `max_metric_calls=40` on GEPA, choosing Python `GEPARootAgentOptimizer` whenever `SkillToolset` skills must evolve.

<!-- License: Apache-2.0 | Copyright 2026 Eri Santos -->
