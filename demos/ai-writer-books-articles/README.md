# 📚 Google ADK — AI Writer: Multi-Agent Book & Technical Article Authoring Studio (`demos/ai-writer-books-articles`)

> **Tags:** `#multi-agent-orchestration` `#quality-assurance` `#iterative-refinement` `#content-automation` `#sequential-loop-workflow` `#bounded-token-loop` `#google-adk`  
> *"Separate creative generation from quantitative critique and iterative revision. Bound every refinement loop with an explicit quality rubric and `exit_loop` (`tool_context.actions.escalate = True`) so manuscripts converge on publication quality without unbounded token burn."*

This demo implements a **4-Stage Multi-Agent Book & Technical Article Authoring Studio** powered by **Google Agent Development Kit (ADK)** (`SequentialAgent` + `LoopAgent` + `exit_loop`). It supports authoring both **Multi-Chapter O'Reilly-Style Mini-Books** and **Deep-Dive Technical Articles**, evaluating each draft across a **4-Dimension Editorial Rubric (`1.0–10.0` scale)** and terminating the `LoopAgent` early as soon as the quality gate ($\ge 8.8 / 10.0$) is met.

---

## 🏗️ 4-Stage Multi-Agent Orchestration Topology (`ai_writer_agent/agent.py`)

| Stage | ADK Agent Name | ADK Class | State Contract (`output_key` & Tools) | Architectural Responsibility |
| :---: | :--- | :--- | :--- | :--- |
| **1** | [`blueprint_architect_agent`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/ai-writer-books-articles/ai_writer_agent/agent.py) | `LlmAgent` | `output_key="manuscript_blueprint"` | Designs the structured Chapter/Section Outline, Target Persona, Mermaid Diagram Plan, and Runnable Python Code Plan. |
| **2** | [`initial_draft_writer_agent`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/ai-writer-books-articles/ai_writer_agent/agent.py) | `LlmAgent` | `output_key="current_draft"` + `capture_draft_snapshot_callback` | Authors the complete Version 1 (`v1`) manuscript in Markdown with Mermaid diagrams and Python code blocks. |
| **3** | [`editorial_refinement_loop`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/ai-writer-books-articles/ai_writer_agent/agent.py) | `LoopAgent` (`max_iterations=3`) | Wraps `editorial_critic_agent` $\rightarrow$ `manuscript_reviser_agent` | Iteratively critiques and upgrades `current_draft` until `overall_score >= 8.8` triggers `exit_loop` (`escalate=True`). |
| **3a** | [`editorial_critic_agent`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/ai-writer-books-articles/ai_writer_agent/agent.py) | `LlmAgent` | `tools=[record_editorial_critique, approve_manuscript_and_exit_loop]` | Scores `current_draft` across 4 dimensions and calls `approve_manuscript_and_exit_loop` (`tool_context.actions.escalate = True`) when `overall_score >= 8.8`. |
| **3b** | [`manuscript_reviser_agent`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/ai-writer-books-articles/ai_writer_agent/agent.py) | `LlmAgent` | `output_key="current_draft"` | Upgrades `current_draft` (`v1` $\rightarrow$ `v2`) incorporating every actionable fix from `latest_critique`. |
| **4** | [`publisher_exporter_agent`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/ai-writer-books-articles/ai_writer_agent/agent.py) | `LlmAgent` | `tools=[export_manuscript_markdown]`, `output_key="published_manuscript"` | Compiles Executive Abstract, Table of Contents, and exports `<slug>.md` + `<slug>_audit.json` to [`output/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/ai-writer-books-articles/output/). |

```mermaid
flowchart LR
    U["User Topic / Preset<br/>(Mini-Book or Article)"]

    subgraph ROOT["root_agent: SequentialAgent (ai_writer_studio_pipeline)"]
        direction LR
        S1["1. blueprint_architect_agent<br/>(LlmAgent • gemini-2.5-flash)<br/>output_key='manuscript_blueprint'"]
        S2["2. initial_draft_writer_agent<br/>(LlmAgent • gemini-2.5-flash)<br/>output_key='current_draft' (v1)"]

        subgraph LOOP["3. editorial_refinement_loop (LoopAgent • max_iterations=3)"]
            direction TB
            C["3a. editorial_critic_agent<br/>(LlmAgent • 4-Dim Rubric 1-10)<br/>Tools: record_editorial_critique,<br/>approve_manuscript_and_exit_loop"]
            R["3b. manuscript_reviser_agent<br/>(LlmAgent • Applies Critique Fixes)<br/>output_key='current_draft' (v2)"]
            C -- "Score < 8.8<br/>(Continue Loop)" --> R
            R -- "Next Cycle" --> C
        end

        S4["4. publisher_exporter_agent<br/>(LlmAgent • TOC + Metadata)<br/>Tool: export_manuscript_markdown"]

        S1 --> S2 --> LOOP --> S4
        C -. "Score >= 8.8<br/>tool_context.actions.escalate = True<br/>(Early Exit Loop)" .-> S4
    end

    OUT["Exported Manuscript<br/>output/&lt;slug&gt;.md +<br/>output/&lt;slug&gt;_audit.json"]
    U --> S1
    S4 --> OUT
```

---

## 📊 4-Dimension Editorial Critique Rubric & Quality Gate

Each iteration of `editorial_critic_agent` evaluates `{current_draft}` via [`record_editorial_critique`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/demos/ai-writer-books-articles/ai_writer_agent/tools.py):

$$\text{Overall Score} = 0.35 \times \text{Technical Depth} + 0.25 \times \text{Structural Coherence} + 0.20 \times \text{Code and Diagrams} + 0.20 \times \text{Prose Clarity}$$

| Iteration | Manuscript Version | Technical Depth (`35%`) | Structural Coherence (`25%`) | Code & Diagrams (`20%`) | Prose Clarity (`20%`) | Weighted Overall Score | LoopAgent Gate Action |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **#1** | `v1` (Initial Draft) | `8.20 / 10` | `8.00 / 10` | `7.90 / 10` | `8.30 / 10` | **`8.11 / 10`** | 🔄 **Below `8.8` Gate:** Issue 3 actionable fixes to `manuscript_reviser_agent` |
| **#2** | `v2` (Revised Manuscript) | `9.50 / 10` | `9.30 / 10` | `9.20 / 10` | `9.20 / 10` | **`9.33 / 10`** | ✅ **Meets `8.8` Gate:** Call `approve_manuscript_and_exit_loop` (`escalate=True`) |

---

## 🚀 Quickstart (3 Ways to Run)

### 1. One-Command CLI Demo (`demo.py`)
Executes both a **Technical Article** run (*"Designing Production Multi-Agent Systems with Google ADK"*) and a **3-Chapter Mini-Book** run (*"Enterprise Agentic AI Architecture on Vertex AI"*), printing stage traces, rubric tables, and saving `.md` + `_audit.json` files into `output/`:

```bash
cd demos/ai-writer-books-articles
uv sync
uv run python demo.py
```

### 2. Interactive FastAPI Authoring Studio Web UI (`web_ui.py` on `:8082`)
Launches the dark-mode split-pane **AI Writer Authoring Studio** on `http://127.0.0.1:8082` (auto-forwarded by VS Code Remote SSH on Cloudtop) to test any of the 4 presets or custom prompts, inspect `v1` vs. `v2` drafts, view rubric scorecards, and download exported Markdown publications:

```bash
cd demos/ai-writer-books-articles
uv run python web_ui.py
# Open http://localhost:8082 in your browser
```

### 3. Native Google ADK Web UI (`adk web`)
Inspects the `root_agent` (`SequentialAgent` + `LoopAgent`) inside the official ADK developer web console:

```bash
cd demos/ai-writer-books-articles
uv run adk web --host 127.0.0.1 --port 8000
```

---

## 🧪 Running the Automated Pytest Suite

```bash
cd demos/ai-writer-books-articles
uv run pytest -v
```
