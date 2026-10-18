# ⚡ Lesson: Graph Fan-Out & Barrier Synchronization (`Workflow` + `JoinNode`)

> ⏱️ **Estimated Time:** 30 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Tier Available (Google AI Studio API Key) or Vertex AI

## 💡 Why This Matters

In ADK 2.0+, legacy `ParallelAgent` and `SequentialAgent` classes are `@deprecated` in favor of unified graph orchestration via **`Workflow`**. By connecting `"START"` to a list of concurrent nodes and converging them into a **`JoinNode`**, you get deterministic fan-out/fan-in barrier synchronization, configurable `max_concurrency`, and unified checkpoint/resumability support in a single graph.

## 🎯 Learning Objectives

1. **Replace `ParallelAgent` with `Workflow` Fan-Out:** Declare concurrent branches using tuple edges `("START", [branch_a, branch_b, branch_c])`.
2. **Synchronize Concurrent Branches with `JoinNode`:** Use `JoinNode` as a barrier that waits for all upstream predecessors to finish and collects their outputs into a dictionary `{node_name: output}`.
3. **Control Concurrency & Map-Reduce Fan-Out:** Configure `Workflow(max_concurrency=3)` (and in ADK 2.12+, `Edge(..., parallel_worker=True, max_parallel_workers=...)` for dynamic map-style fan-out).

## 🌟 Architecture & Flow

```mermaid
flowchart LR
    Start(["START"]) --> R1["RenewableEnergyResearcher<br/>(output_key: renewable_energy_result)"]
    Start --> R2["ElectricVehicleResearcher<br/>(output_key: ev_technology_result)"]
    Start --> R3["CarbonCaptureResearcher<br/>(output_key: carbon_capture_result)"]
    R1 --> Join["JoinNode(name='join_research_branches')<br/>Barrier Synchronization"]
    R2 --> Join
    R3 --> Join
    Join --> Synth["CleanTechSynthesizer<br/>(Combines all 3 reports)"]
```

## 📂 Code Structure

- [`agent.py`](./agent.py): Defines 3 `LlmAgent` researchers, a `JoinNode` barrier, a `CleanTechSynthesizer` agent, and the `Workflow` graph.
- [`agent_noweb.py`](./agent_noweb.py): Terminal runner verifying all 3 branches join at `JoinNode` before synthesis.

## 🚀 How to Run

```bash
cd workshops/google-adk-intermediate/parallel_agent_01_workflow
uv run python agent_noweb.py --offline
```

## 📚 Official Documentation & References

- [Google ADK Multi-Agent Systems & Workflows](https://adk.dev/agents/multi-agents/)
- [Legacy `ParallelAgent` Reference (`parallel_agent_00_googlesearch_outputkey`)](../parallel_agent_00_googlesearch_outputkey/README.md)
