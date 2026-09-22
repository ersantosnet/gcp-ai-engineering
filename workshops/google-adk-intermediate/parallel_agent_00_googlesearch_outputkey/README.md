# ⚡ Lesson: Concurrent Multi-Agent Research (`ParallelAgent` & Map-Reduce)


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

Building reliable AI agents requires more than a single LLM prompt—you need structured state, deterministic tool execution, guardrails, and multi-agent coordination. **Lesson: Concurrent Multi-Agent Research (`ParallelAgent` & Map-Reduce)** shows you how to engineer modular, observable, and production-ready AI agents using the **Google Agent Development Kit (ADK)**.

## 🎯 Learning Objectives

By completing **Lesson: Concurrent Multi-Agent Research (`ParallelAgent` & Map-Reduce)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson: Concurrent Multi-Agent Research (`ParallelAgent` & Map-Reduce)**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Runtime & SDK:**
  - Python `3.11+`, [`uv`](https://docs.astral.sh/uv/) (`uv sync --directory workshops/google-adk-intermediate`), and `google-adk`.
- **Model API Credentials (Choose One):**
  - **Option A — Google AI Studio (Fastest):** A free `GOOGLE_API_KEY` set in `.env` with `GOOGLE_GENAI_USE_VERTEXAI=FALSE`.
  - **Option B — Google Cloud Vertex AI:** A GCP Project with **Vertex AI API** enabled (`gcloud auth application-default login` and `GOOGLE_GENAI_USE_VERTEXAI=TRUE`).

---

When solving complex research problems, querying information sequentially can lead to unacceptably high user latency. **Concurrent fan-out** allows multiple specialized agents to execute simultaneously, each tackling a dedicated facet of the query, followed by a **synthesis merge (fan-in)** stage.

In this lesson, you will learn how to combine Google ADK's **`ParallelAgent`** and **`SequentialAgent`** with the built-in **`google_search`** tool to build a high-performance research-and-synthesis pipeline.

---

## 🌟 Architecture & Map-Reduce Flow

The pipeline uses a **Scatter-Gather (Map-Reduce)** pattern:
1. **Fan-Out (Parallel)**: Two independent research agents execute concurrently. Both use Google Search grounding to retrieve real-time data and write their findings to separate session state keys.
2. **Fan-In (Sequential)**: A downstream `MergerAgent` reads both state keys and compiles a unified comparison report.

```mermaid
flowchart TD
    User([User Prompt]) --> Root["SequentialAgent<br/><b>ResearchAndSynthesisAgent</b>"]
    
    subgraph FANOUT["Fan-Out: ParallelAgent (pipeline_agent)"]
        direction LR
        NR["NaturalResourcesAgent<br/><i>(Google Search Grounded)</i><br/><code>output_key: natural_resources_countries</code>"]
        GDP["GDPPerCapitaResearchAgent<br/><i>(Google Search Grounded)</i><br/><code>output_key: gdp_growth_countries</code>"]
    end
    
    Root --> FANOUT
    
    subgraph MERGE["Fan-In: MergerAgent"]
        Merger["MergerAgent<br/><i>Synthesizes {natural_resources_countries}<br/>and {gdp_growth_countries}</i>"]
    end
    
    FANOUT --> MERGE
    MERGE --> FinalOutput([Synthesized Final Report])

    style Root fill:#e8eaf6,stroke:#3f51b5,stroke-width:2px
    style FANOUT fill:#e0f7fa,stroke:#00838f,stroke-dasharray: 5 5
    style NR fill:#e8f5e9,stroke:#2e7d32
    style GDP fill:#fff3e0,stroke:#e65100
    style Merger fill:#f3e5f5,stroke:#6a1b9a,stroke-width:2px
```

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant Seq as SequentialAgent (root_agent)
    participant Par as ParallelAgent
    participant NR as NaturalResourcesAgent
    participant GDP as GDPPerCapitaResearchAgent
    participant State as Shared Session State
    participant Merge as MergerAgent

    User->>Seq: "Analyze resource-rich vs high GDP countries"
    Seq->>Par: Invoke parallel sub-agents
    par Natural Resources Research
        Par->>NR: Search & summarize
        NR-->>Par: Countries rich in resources
        NR->>State: Store "natural_resources_countries"
    and GDP per Capita Research
        Par->>GDP: Search top 5 GDP per capita
        GDP-->>Par: Top 5 GDP per capita list
        GDP->>State: Store "gdp_growth_countries"
    end
    Par-->>Seq: Parallel stage finished
    Seq->>Merge: Invoke MergerAgent with formatted state inputs
    State-->>Merge: Inject {natural_resources_countries}, {gdp_growth_countries}
    Merge-->>Seq: Final synthesized comparison table
    Seq-->>User: Deliver complete report
```

---

## 🔑 Key Concepts

### 1. The `ParallelAgent` Container
`ParallelAgent` wraps a collection of sub-agents and schedules their execution concurrently using asynchronous worker tasks:
```python
from google.adk.agents import ParallelAgent

parallel_agent = ParallelAgent(
    name="pipeline_agent",
    description="Run multiple parallel agents in parallel to gather information.",
    sub_agents=[natural_resource_agent, gdp_percapita_agent],
)
```

### 2. State Isolation & Separate Output Keys
To avoid race conditions between parallel agents, each worker must write to its own dedicated `output_key`:
* `natural_resource_agent` writes to: `natural_resources_countries`
* `gdp_percapita_agent` writes to: `gdp_growth_countries`

### 3. Merging via `SequentialAgent`
We wrap the `ParallelAgent` and the `MergerAgent` inside a root `SequentialAgent`:
```python
root_agent = SequentialAgent(
    name="ResearchAndSynthesisAgent",
    sub_agents=[parallel_agent, merger_agent],
)
```
Because `merger_agent` executes strictly *after* `parallel_agent` finishes, it is guaranteed that both state keys are populated and ready for template interpolation:
```python
merger_agent = LlmAgent(
    name="MergerAgent",
    model="gemini-2.5-flash",
    instruction="""Synthesize the following:
- Resources: {natural_resources_countries}
- GDP: {gdp_growth_countries}
""",
)
```

---

## 📂 Code Structure

* [`agent.py`](./agent.py): Declarative definition exposing `root_agent` combining `ParallelAgent` and `SequentialAgent`.
* [`agent_noweb.py`](./agent_noweb.py): Standalone CLI runner script utilizing `Runner` and `SessionService` to test offline.

---

## 🚀 How to Run

### 1. Interactive Web UI (`adk web`)
From the `workshops/google-adk-intermediate` folder:
```bash
adk web
```
Select **`parallel_agent_00_googlesearch_outputkey`** and submit:
```text
Compare global natural resource wealth with GDP prosperity.
```
Watch the UI trigger parallel search tasks simultaneously, then merge the output into an executive summary.

### 2. Standalone Terminal Runner (`agent_noweb.py`)
Run the script directly in your terminal:
```bash
uv run python agent_noweb.py
```

---

## 📚 Official Documentation & References

* [Google ADK Multi-Agent Orchestration](https://adk.dev/agents/multi-agent/)
* [ParallelAgent Reference](https://adk.dev/agents/multi-agent/#parallelagent)
* [Google Search Grounding Tool](https://adk.dev/tools-custom/google-search/)
* [Shared Session State & Templates](https://adk.dev/agents/state/)
