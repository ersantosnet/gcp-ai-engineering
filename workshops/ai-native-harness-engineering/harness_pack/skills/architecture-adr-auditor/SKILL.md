---
name: architecture-adr-auditor
description: Audits AI-Native Architecture Decision Records (ADRs) against the 4-Plane Stack, 8-Primitive Matrix, KV prefix caching, and Pareto latency/cost bounds.
license: Apache-2.0
compatibility: antigravity, google-adk>=2.9.0
---

# Architecture ADR Auditor Skill

Use this skill whenever the user asks to evaluate, critique, or score an AI-native architecture proposal or Architecture Decision Record (ADR).

## Step-by-Step Procedure

1. **Load the Scoring Rubric (Level 3 Resource):**
   Read [`references/adr_rubric.md`](references/adr_rubric.md) to load the 5-pillar quantitative rubric (Determinism Boundary, KV Prefix Alignment, Orchestration Topology, Tool/MCP Strategy, and Security Governance).
2. **Run the Deterministic ADR Scorer Script:**
   Execute [`scripts/score_adr.py`](scripts/score_adr.py) against the target ADR JSON/Markdown specification:
   ```bash
   python3 scripts/score_adr.py --spec-json '{"model_tier":"gemini-3.8-flash","orchestration":"workflow_dag","tool_strategy":"progressive_skills","kv_prefix_aligned":true,"has_hooks":true}'
   ```
3. **Synthesize Remediation Recommendations:**
   Report any pillar scoring below `80/100` and recommend specific shifts along the 8-Primitive Matrix.
