# 🧠 Agent Skills Injection Architecture

This blueprint illustrates how **Google Agent Skills** are packaged, installed, and dynamically loaded into modern AI coding assistants.

---

## 🏛️ Skills Injection Flowchart

```mermaid
flowchart TD
    subgraph DEV_MACHINE["Developer Workstation"]
        USER["Developer / Engineer"] --> CMD["uvx google-agents-cli setup"]
    end

    subgraph SETUP_PROCESS["Setup Execution Pipeline"]
        CMD --> CLI_CHECK["1. Install google-agents-cli via uv tool"]
        CLI_CHECK --> DETECT["2. Detect Installed AI Coding Agents<br/>(Antigravity CLI, Claude Code, Cursor, Windsurf)"]
        DETECT --> NPX["3. Execute npx skills add google/agents-cli -y -g"]
        NPX --> GLOBAL_STORE["4. Store in ~/.agents/skills/"]
        GLOBAL_STORE --> SYMLINK["5. Link into IDE-Specific Directories<br/>(~/.gemini/config/skills, ~/.claude/skills)"]
    end

    subgraph SKILLS_SUITE["Bundled Google Agent Skills (7 Core Skills)"]
        S1["google-agents-cli-workflow<br/>(Lifecycle Rules, Specs, Model Selection)"]
        S2["google-agents-cli-adk-code<br/>(ADK Python API, Tools, Callbacks, State)"]
        S3["google-agents-cli-scaffold<br/>(create, enhance, upgrade, templates)"]
        S4["google-agents-cli-eval<br/>(Flywheel, Datasets, LLM-as-Judge)"]
        S5["google-agents-cli-deploy<br/>(Agent Runtime, Cloud Run, GKE, Terraform)"]
        S6["google-agents-cli-publish<br/>(Gemini Enterprise & A2A Cards)"]
        S7["google-agents-cli-observability<br/>(Cloud Trace & BigQuery Analytics)"]
    end

    SYMLINK --> S1 & S2 & S3 & S4 & S5 & S6 & S7

    subgraph RUNTIME["Coding Agent Execution (Progressive Disclosure)"]
        PROMPT["User Prompt:<br/>'Create an expense report agent'"] --> ASSISTANT["AI Coding Assistant<br/>(e.g., Antigravity CLI / Claude Code)"]
        ASSISTANT --> TRIGGER{"Task Requires<br/>Specialized Knowledge?"}
        TRIGGER -->|"Scaffolding"| S3
        TRIGGER -->|"Writing Tools"| S2
        TRIGGER -->|"Running Evals"| S4
        TRIGGER -->|"Cloud Deploy"| S5
        S1 & S2 & S3 & S4 & S5 & S6 & S7 -.->|"Inject Detailed Schema & Instructions"| ASSISTANT
        ASSISTANT --> ACTION["Execute Precise CLI Commands & Code Without Hallucinations"]
    end
```

---

## 🔑 Key Architectural Insights

1. **The Open Agent Skills Standard**:
   - Skills are structured directories with a `SKILL.md` file featuring YAML frontmatter (`name`, `description`, `metadata`) followed by markdown instructions.
   - Originally created by Anthropic and adopted across the AI industry, skills allow any tool provider to teach coding agents how to use their APIs.
2. **Progressive Disclosure (Token Conservation)**:
   - Only short skill descriptions (~50 tokens each) are loaded into the initial agent context.
   - The full instructions (~1,500–5,000 tokens) are loaded **on-demand** only when the user's request triggers that specific capability.
3. **Zero API Hallucination**:
   - Because the coding agent reads the exact syntax, parameter defaults, and directory structures from the skill, it avoids guessing non-existent parameters or older deprecated SDK methods.
