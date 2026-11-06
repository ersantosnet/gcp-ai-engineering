# 🔄 The 8-Phase Agent Development Lifecycle

This architecture blueprint details the complete, end-to-end engineering journey for building Google ADK agents with `agents-cli`.

---

## 🏛️ System Architecture Flowchart

```mermaid
flowchart TD
    subgraph P0["Phase 0: Understand & Spec"]
        S0["User / Product Goals"] --> S1["Ask Clarifying Questions<br/>(Tools, Constraints, Hosting)"]
        S1 --> S2["Write .agents-cli-spec.md"]
        S2 --> S3["Spec Gate Approval"]
    end

    subgraph P1["Phase 1: Scaffold"]
        S3 --> SC1["agents-cli scaffold create &lt;name&gt;"]
        SC1 --> SC2{"Mode Selection"}
        SC2 -->|"Prototype"| SC3["--prototype (Fast Local Dev)"]
        SC2 -->|"Full"| SC4["--deployment-target + --cicd-runner"]
        SC3 --> LAYOUT["Generate Standard App Layout<br/>(app/agent.py, tests/eval/, GEMINI.md)"]
        SC4 --> LAYOUT
    end

    subgraph P2["Phase 2: Build"]
        LAYOUT --> B1["Define Type-Annotated Python Tools"]
        B1 --> B2["Bind Tools to LlmAgent / App"]
        B2 --> B3["agents-cli playground (Hot Reload Web UI)"]
        B2 --> B4["agents-cli run 'prompt' (Smoke Test)"]
        B2 --> B5["agents-cli lint --fix (Ruff Quality Gate)"]
    end

    subgraph P3["Phase 3: Orchestrate"]
        B5 --> O1{"Single Agent or Multi-Agent?"}
        O1 -->|"Single"| EVAL["Proceed to Evaluation"]
        O1 -->|"Team"| O2["Compose SequentialAgent / ParallelAgent / Workflow"]
        O2 --> EVAL
    end

    subgraph P4["Phase 4: Evaluate (Quality Flywheel)"]
        EVAL --> EV1["Prepare tests/eval/datasets/"]
        EV1 --> EV2["agents-cli eval run<br/>(Generate Traces + Grade with Judge)"]
        EV2 --> EV3{"Thresholds Met?"}
        EV3 -->|"No"| EV4["agents-cli eval analyze & optimize"]
        EV4 --> B1
        EV3 -->|"Yes"| ENHANCE["agents-cli eval compare (Regression Check)"]
    end

    subgraph P5["Phase 5: Deploy"]
        ENHANCE --> D1{"Is Prototype?"}
        D1 -->|"Yes"| D2["agents-cli scaffold enhance . --deployment-target ..."]
        D1 -->|"No"| D3["agents-cli infra single-project (Terraform)"]
        D2 --> D3
        D3 --> D4["agents-cli deploy"]
        D4 --> D5["Verify Health & Liveness Probes"]
    end

    subgraph P6["Phase 6: Publish"]
        D5 --> PUB1{"Register with Enterprise Catalog?"}
        PUB1 -->|"Yes"| PUB2["agents-cli publish gemini-enterprise"]
        PUB1 -->|"A2A"| PUB3["Expose /.well-known/agent-card.json"]
        PUB2 --> OBS
        PUB3 --> OBS
    end

    subgraph P7["Phase 7: Observe"]
        OBS["Production Traffic"] --> OB1["Cloud Trace (OpenTelemetry Spans)"]
        OBS --> OB2["Cloud Logging & GCS Exporter"]
        OBS --> OB3["BigQuery Agent Analytics (Looker Dashboards)"]
    end
```

---

## 📌 Lifecycle Phase Summary

| Phase # | Phase Name | Primary Artifact / File | Key CLI Commands |
|---|---|---|---|
| **Phase 0** | **Understand & Spec** | `.agents-cli-spec.md` | Interactive interview, spec approval |
| **Phase 1** | **Scaffold** | `app/agent.py`, `pyproject.toml` | `agents-cli scaffold create <name> --prototype` |
| **Phase 2** | **Build & Dev Loop** | `app/agent.py` | `agents-cli playground`, `run`, `lint` |
| **Phase 3** | **Orchestrate** | Multi-agent DAGs | `SequentialAgent`, `ParallelAgent`, `Workflow` |
| **Phase 4** | **Evaluate** | `tests/eval/datasets/*.json` | `agents-cli eval run`, `compare`, `optimize` |
| **Phase 5** | **Deploy** | `deployment/terraform/` | `agents-cli scaffold enhance`, `deploy` |
| **Phase 6** | **Publish** | `/.well-known/agent-card.json` | `agents-cli publish gemini-enterprise` |
| **Phase 7** | **Observe** | BigQuery Tables & Traces | `agents-cli infra single-project --project ...` |
