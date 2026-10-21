# 📦 Module 06 — AI-Native Application Architecture, Pareto Tradeoffs & SpecForge Capstone

> **Executive References:** [Synthesis Lecture](../lectures/06_architecting_ai_native_applications_and_pareto_tradeoffs.md) • [Architecture Blueprint](../architectures/06_ai_native_ux_sidecars_a2ui_and_control_plane.md) • [Decision Matrix Cheatsheet](../cheatsheets/01_master_8_primitive_decision_matrix.md) • [Foundational Applied AI Track](../../../learning/16-agents-and-tool-use/README.md)

---

## 1. Module Overview & Architectural Flow

```mermaid
flowchart LR
    L1["06.1: The 4-Plane AI-Native Architecture & D"] --> L2["06.2: 8-Primitive Decision Matrix & Multi-Ob"]
    L2 --> L3["06.3: Transcript Auditing (`transcript.jsonl"]
    L3 --> L4["06.4: Capstone: SpecForge AI-Native Architec"]
```

---

## 2. Sub-Module Lesson Catalog (`4` Runnable Lessons)

| Lesson | Directory | Core Engineering Build | Key Tradeoff Analyzed |
| :---: | :--- | :--- | :--- |
| **`06.1`** | [`01_ai_native_four_plane_architecture_and_boundaries`](01_ai_native_four_plane_architecture_and_boundaries/README.md) | Designing AI-native applications from scratch: pushing determinism to the boundaries, decoupling authoritative SQLite/Cloud SQL state from disposable LLM context projections, and emitting reversible state diffs. | 'Chatbot bolted onto legacy CRUD' (chat history as database) vs. true AI-Native Architecture (authoritative state store + reversible artifacts). |
| **`06.2`** | [`02_pareto_tradeoff_simulator_latency_cost_reliability`](02_pareto_tradeoff_simulator_latency_cost_reliability/README.md) | Running `score_8_primitives`, `compute_pareto_frontier`, and `recommend_architecture` across p99 latency, monthly USD token cost, determinism, security blast radius, and $p^k$ pass rate. | Navigating the 4D Latency–Cost–Reliability–Safety Pareto frontier under strict production SLA and FinOps constraints. |
| **`06.3`** | [`03_observability_transcripts_owasp_and_eval_flywheel`](03_observability_transcripts_owasp_and_eval_flywheel/README.md) | Parsing `.system_generated/logs/transcript.jsonl` (`truncated_fields`), correlating OpenTelemetry GenAI spans (`assistToken`), and enforcing OWASP Agentic Top 10 (`ASI02`, `ASI03`, `ASI08`, `ASI10`) CI regression gates. | Ad-hoc manual spot checks vs. automated trajectory & rubric CI gates verifying reduced retries and zero security regressions. |
| **`06.4`** | [`04_capstone_specforge_ai_native_architecture_studio`](04_capstone_specforge_ai_native_architecture_studio/README.md) | Full-stack FastAPI + HTML/CSS/JS workbench (`app/server.py`) uniting the 8-Primitive Scorer, Multi-Objective Pareto Explorer, live Antigravity 6-Event Hook & `SKILL.md` Playground, and Dual-Transport `FastMCP` Inspector (`<dialog>` modals & status toasts — `0` native browser alerts). | End-to-end synthesis uniting all 4 architectural planes and all 8 primitives in one verified, Cloudtop-ready codebase. |

---

## 3. Running This Module Locally (`$0` Default `--dry-run`)

```bash
# Run all demo.py and solution.py scripts in Module 06
for d in 06-ai-native-architecture-tradeoffs-and-capstone/*/; do
  ../.venv/bin/python "$d/demo.py" --dry-run
  ../.venv/bin/python "$d/solution.py"
done
```
