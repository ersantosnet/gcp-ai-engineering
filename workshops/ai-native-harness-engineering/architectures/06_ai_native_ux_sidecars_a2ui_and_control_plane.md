# Architecture 06 — AI-Native UX Surfaces: AuxPane UI Sidecars (`sidecar.json` + `agentapi`) & Declarative `A2UI`

> **Scope:** Integrating human-on-the-loop visual control planes using **Antigravity UI Sidecars** (`sidecar.json`, `ANTIGRAVITY_SIDECAR_WEB_PORT`, `agentapi`) and cross-runtime **A2UI (`v0.8` & `v0.9`)** declarative component catalogs.

---

## 1. Sidecar & A2UI Bidirectional Control Flow

```mermaid
sequenceDiagram
    autonumber
    participantHost as Antigravity Host (Editor + AuxPane)
    participant Sidecar as UI Sidecar Server (ANTIGRAVITY_SIDECAR_WEB_PORT)
    participant Preload as Sidecar Web UI (preload.js + CSS Theme Vars)
    participant AgentAPI as agentapi CLI Bridge
    participant Agent as Active Agent Conversation / Remote A2UI Agent

    participantHost->>Sidecar: Spawn command from sidecar.json with ANTIGRAVITY_SIDECAR_WEB_PORT
    Sidecar-->>Preload: Serve HTML/CSS/JS using --background, --foreground, --primary, --card
    Preload->>Sidecar: User Clicks Action inside Custom <dialog> Modal (Zero native alert/confirm)
    Sidecar->>AgentAPI: Execute agentapi send <conversation_id> "Run ADR audit"
    AgentAPI->>Agent: Deliver Structured Prompt to Active Agent
    Agent-->>Preload: Emit Artifact File or Declarative A2UI v0.9 JSON Payload (MaterialCard / MaterialTable)
```

---

## 2. UI Extension Paradigm Comparison

| Surface Mechanism | Runtime Contract | Component & Styling System | Best Architectural Fit |
| :--- | :--- | :--- | :--- |
| **Antigravity AuxPane UI Sidecar (`sidecar.json`)** | Host spawns server process (`command` + `args`) listening on `os.environ["ANTIGRAVITY_SIDECAR_WEB_PORT"]`; declares `agent_permissions.workspace_uris` for shared files. | Full HTML/CSS/JS or React/Vite using host CSS variables (`--background`, `--foreground`, `--card`, `--border`) + `window.sidecar` & `agentapi` CLI. | Persistent developer cockpits, live architecture visualizers, interactive Pareto explorers, and multi-agent dashboards. |
| **Declarative `A2UI` (`v0.8` & `v0.9`)** | Agent returns structured JSON UI specification alongside A2A `AgentCard` without shipping raw executable JS. | **Basic Catalog** (`Row`, `Column`, `Card`, `Modal`, `Tabs`, `ChoicePicker`) & **Material Catalog** (`MaterialCard`, `MaterialDialog`, `MaterialTable`). | Cross-runtime enterprise agents rendering safe, structured approval forms and data tables inline in chat. |
| **Markdown Artifacts (`implementation_plan.md`, etc.)** | Written to `<appDataDir>/brain/<conversation-id>` with `ArtifactMetadata` (`UserFacing`, `RequestFeedback`). | GitHub-Flavored Markdown, Mermaid diagrams, KaTeX math, `carousel` slides, and `.url.json` bookmarks. | Implementation plans (`Proceed` approval gate), task checklists, and walkthrough audit reports. |

---

## 3. Related References
- [Module 02.4: Cross-Runtime A2A AgentCards & A2UI](../02-agentic-workflows-swarms-and-topologies/04_cross_runtime_a2a_agent_cards_and_a2ui/README.md)
- [Module 04.4: Custom Agents, Plugins, Sidecars & agentapi](../04-harness-engineering-and-antigravity/04_custom_agents_plugins_sidecars_and_agentapi/README.md)
- [Module 06.4: SpecForge AI-Native Architecture Studio Capstone](../06-ai-native-architecture-tradeoffs-and-capstone/04_capstone_specforge_ai_native_architecture_studio/README.md)
