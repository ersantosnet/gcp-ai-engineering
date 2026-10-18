# Lecture 01: Phase 0 Spec-Driven Design & Project Scaffolding

In Lecture 01, we examine the critical first steps of agent engineering: writing a formal design specification (`.agents-cli-spec.md`) and bootstrapping clean, reproducible projects using `agents-cli scaffold create`.

---

## 1. Why Start with a Spec? (Phase 0: Understand)

Jumping straight into code without defining operational constraints leads to wasted engineering cycles. The **Spec Gate** ensures that both human developers and AI coding assistants agree on key parameters before any files are generated:

### Core Questions of the Spec Gate
1. **Core Problem**: What exact task will the agent automate?
2. **Tools & Integrations**: What external databases, APIs, or MCP servers must the agent interact with?
3. **Safety Guardrails**: What must the agent *never* do? (e.g. unauthorized financial transactions, PII exposure).
4. **Hosting & Deployment**: Is this a fast local prototype (`--prototype`) or a full enterprise deployment?

Once answered, document these in `.agents-cli-spec.md`:
```markdown
# Agent Specification: Invoice Auditor Agent
- **Purpose**: Automatically audit incoming PDF invoices and calculate discrepancy rates.
- **Tools**: extract_invoice_data, query_erp_database, flag_discrepancy.
- **Constraints**: Never approve payments over $10,000 without human confirmation.
- **Deployment**: Prototype first, deploying to Cloud Run in Phase 5.
```

---

## 2. Project Scaffolding (Phase 1: Scaffold)

With the spec approved, use `agents-cli` to scaffold the project structure.

### The Prototype-First Philosophy
Google strongly recommends starting with `--prototype`:
```bash
agents-cli scaffold create invoice-auditor --prototype --yes
```
* **Why Prototype First?** It creates a zero-infrastructure project that runs 100% locally. You can develop your tools and iterate prompts without provisioning cloud resources, waiting for Terraform, or incurring GCP costs.
* **Non-Destructive Enhancement Later**: When your agent logic is verified, running `agents-cli scaffold enhance .` adds Dockerfiles, Terraform scripts, and CI/CD pipelines in-place.

### Scaffolding Command Syntax
```bash
agents-cli scaffold create <project-name> \
  --agent <template> \
  --deployment-target <agent_runtime|cloud_run|gke|none> \
  --region <gcp-region> \
  --agent-guidance-filename <GEMINI.md|CLAUDE.md|AGENTS.md>
```

### Constraints & Rules
* **Project Name**: Maximum 26 characters, lowercase letters, numbers, and hyphens only (enforced for Cloud Run and GCP resource name limits).
* **Do NOT `mkdir` beforehand**: The CLI creates the directory automatically. Creating the folder manually beforehand can cause template extraction errors.

---

## 3. Generated Project Layout Anatomy

```text
invoice-auditor/
├── app/
│   ├── __init__.py               # Exports root `app` object
│   └── agent.py                  # Core agent definition, tools, and root_agent
├── tests/
│   ├── eval/
│   │   ├── datasets/
│   │   │   └── basic-dataset.json# Seed evaluation test cases
│   │   ├── eval_config.yaml      # Evaluation metrics and judge model configuration
│   │   └── metrics.py            # Custom metric functions
│   └── integration/
│       └── test_agent.py         # Pytest integration tests
├── pyproject.toml                # Dependencies managed by uv (google-adk, etc.)
├── GEMINI.md                     # Coding assistant rules (auto-loaded by Antigravity)
└── .env                          # Local environment variables and API keys
```
