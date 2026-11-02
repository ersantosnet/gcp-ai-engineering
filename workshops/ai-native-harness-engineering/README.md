# 🏛️ AI-Native Application Architecture, Agent Skills (`SKILL.md`), Antigravity Harness Engineering & MCP Servers

> **Theme:** AI-Native Systems, Progressive Agent Skills, Cybernetic Harness Engineering & Model Context Protocol (MCP) | **Platform:** Google Antigravity, Google ADK 2.x & Gemini Enterprise Agent Platform

> ⏱️ **Estimated Time:** 6–8 hours (Full 6-Module Curriculum) | 📊 **Level:** Intermediate to Staff / Principal | 💰 **Cost:** $0 Local (`--dry-run` Simulation Default) / Pay-As-You-Go on GCP (`--live` Mode)

## 💡 Why This Matters

Modern AI engineering has crossed a fundamental architectural inflection point: **the frontier model is no longer the sole determinant of production reliability—the surrounding harness is**.

$$\text{Reliable AI-Native System} = \underbrace{\text{Model}}_{\text{Probabilistic Engine}} + \underbrace{\text{Context \& Skills}}_{\text{Progressive Knowledge}} + \underbrace{\text{Harness (Guides + Sensors)}}_{\text{Deterministic Envelope}} + \underbrace{\text{Control Flow \& Tools (Workflows / Agents / MCP)}}_{\text{Bounded Execution}}$$

An unverified multi-step agent with $91\%$ single-step accuracy ($p = 0.91$) across a $10$-step engineering workflow succeeds only $0.91^{10} \approx 38.9\%$ of the time. Conversely, stuffing 50 domain manuals into a static system prompt or mounting 50 eager MCP tools burns $35,000+$ context tokens before Turn 1, degrades instruction following ("lost in the middle"), and destroys KV-cache hit rates when dynamic timestamps appear at the top of the prompt.

This **6-Module, 24-Lesson Workshop** teaches how to design, build, govern, and benchmark **AI-Native Applications** from first principles—uniting **Prompt & Context Systems**, **Deterministic Workflows vs. Multi-Agent Swarms**, **Agent Skills (`SKILL.md` Progressive Disclosure)**, **Google Antigravity Harness Internals** (`AGENTS.md`, `20k`-token rule budgets, `hooks.json` across all 6 lifecycle events, Custom Agents, Plugins, and runnable `AuxPane` UI Sidecars), **Dual-Transport MCP Servers** (`stdio` + `Streamable HTTP`), and **Multi-Objective Pareto Tradeoff Engineering**.

> 🔗 **Applied AI Engineering Curriculum Cross-Links:**
> - For foundational token mechanics, basic few-shot prompting, and introductory RAG patterns, see [12-prompt-and-context-engineering](../../learning/12-prompt-and-context-engineering/README.md).
> - For introductory ReAct loops, single-function tool calling, and basic memory patterns, see [16-agents-and-tool-use](../../learning/16-agents-and-tool-use/README.md).

---

## 🎯 Learning Objectives

By completing this **6-Module, 24-Sub-Module Workshop**, you will be able to:
1. **Engineer KV-Cache-Aligned Prompt & Context Pipelines:** Structure static-prefix-first prompts (`Identity -> Always-On Rules -> Sorted Tool Schemas -> Sorted Skill Metadata -> Dynamic History`) achieving `>85%` 64-token block KV-cache hits, enforce grammar-constrained Pydantic v2 outputs, and prevent indirect prompt injection via spotlighting, capability taint tracking, and Model Armor.
2. **Navigate the Orchestration Spectrum (`Code -> Workflow -> Agent -> Subagent -> run_workflow -> Swarm -> A2A/A2UI`):** Quantify compounding error ($p^k$), isolate subagent context windows, orchestrate deterministic fan-out/verification (`parallel`, `race`, `retry`, `best_of`, `verify`), and connect distributed **A2A** (`AgentCard`) & **A2UI (`v0.8`/`v0.9`)** surfaces.
3. **Author, Validate & Govern Portable Agent Skills (`SKILL.md`):** Build 3-level progressive disclosure skills (`~40` tokens at startup $\to$ `SKILL.md` body $\to$ `references/` & `scripts/`), migrate legacy `.agents/workflows/*.md` files, wire ADK `SkillToolset` + **Agent Sandbox** microVMs, and enforce taint-aware **Semantic Governance Policies** (`DRY_RUN` $\to$ `DENY`).
4. **Master Harness Engineering & Google Antigravity Internals:** Implement feed-forward **Guides** and feedback **Sensors**, simulate Antigravity's 7-level discovery hierarchy and `20,000`-token `defaultRulesBudget` auto-demotion engine, write real **Lifecycle Hooks (`hooks.json`)** for all 6 events (`SessionStart`, `PreToolUse`, `PostToolUse`, `PreInvocation`, `PostInvocation`, `Stop`), and package installable **Plugins (`plugin.json`) + Runnable AuxPane UI Sidecars (`sidecar.json` + `agentapi`)**.
5. **Build & Benchmark Dual-Transport MCP Servers (`FastMCP`):** Implement **Tools, Resources, Prompts, Roots, Sampling, and Elicitation** over both `stdio` and **Stateless Streamable HTTP (`/mcp`)**, run a quantitative **4-Way Benchmark** (*Sandboxed CLI vs. `SKILL.md` vs. Eager MCP vs. Lazy MCP*), and secure enterprise traffic via **Federated Query Mode** and **Agent Gateway** SPIFFE ABAC.
6. **Architect Full-Stack AI-Native Systems on the Pareto Frontier:** Use the **8-Primitive Decision Matrix** and **Multi-Objective Pareto Simulator** to balance p99 latency, FinOps token cost, determinism, and blast radius—culminating in the **SpecForge AI-Native Architecture Studio** (`127.0.0.1:8088`).

---

## 🗺️ Workshop Curriculum & Architecture Map

```mermaid
flowchart TD
    subgraph HUB["Executive Reference Hubs (20 Architectural & Decision Assets)"]
        H1["architectures/ (6 Mermaid Blueprints)"]
        H2["cheatsheets/ (6 Multi-Option Decision Matrices)"]
        H3["lectures/ (6 Deep-Dive Synthesis Lectures) & slides/ (2 Marp Decks)"]
        H4["harness_pack/ (Real Installable Antigravity Plugin, 3 Skills, 6-Event Hooks, Sidecar & FastMCP)"]
    end

    subgraph MODS["6 Hands-On Modules x 4 Sub-Modules = 24 Runnable Lessons"]
        M1["Module 01: Prompt & Context Systems (KV Cache Prefix, Schemas, Compaction & Taint Defense)"]
        M2["Module 02: Agentic Workflows, Subagents, run_workflow, Swarms, A2A & A2UI"]
        M3["Module 03: Agent Skills (SKILL.md Spec, Workflow Migration, ADK SkillToolset & Policy Engine)"]
        M4["Module 04: Harness Engineering & Antigravity (Guides/Sensors, 20k Rule Budget, 6 Hooks & Sidecars)"]
        M5["Module 05: MCP Servers (FastMCP Primitives, Stdio vs Streamable HTTP, 4-Way Benchmark & Gateway)"]
        M6["Module 06: AI-Native 4-Plane Architecture, Pareto Simulator, Transcripts/OTel & SpecForge Capstone"]
    end

    HUB --> M1 --> M2 --> M3 --> M4 --> M5 --> M6
```

---

## 📚 Executive Reference Hubs (`20` Reference Documents)

| Hub Directory | Files Included |
| :--- | :--- |
| **[`architectures/`](architectures/01_ai_native_four_plane_stack_blueprint.md)** | • [`01_ai_native_four_plane_stack_blueprint.md`](architectures/01_ai_native_four_plane_stack_blueprint.md)<br/>• [`02_antigravity_harness_guides_and_sensors_loop.md`](architectures/02_antigravity_harness_guides_and_sensors_loop.md)<br/>• [`03_skills_progressive_disclosure_vs_mcp_memory_layout.md`](architectures/03_skills_progressive_disclosure_vs_mcp_memory_layout.md)<br/>• [`04_workflow_vs_agent_vs_subagent_vs_swarm_topologies.md`](architectures/04_workflow_vs_agent_vs_subagent_vs_swarm_topologies.md)<br/>• [`05_mcp_stdio_vs_streamable_http_and_agent_gateway.md`](architectures/05_mcp_stdio_vs_streamable_http_and_agent_gateway.md)<br/>• [`06_ai_native_ux_sidecars_a2ui_and_control_plane.md`](architectures/06_ai_native_ux_sidecars_a2ui_and_control_plane.md) |
| **[`cheatsheets/`](cheatsheets/01_master_8_primitive_decision_matrix.md)** | • [`01_master_8_primitive_decision_matrix.md`](cheatsheets/01_master_8_primitive_decision_matrix.md)<br/>• [`02_cli_vs_skills_vs_eager_mcp_vs_lazy_mcp_matrix.md`](cheatsheets/02_cli_vs_skills_vs_eager_mcp_vs_lazy_mcp_matrix.md)<br/>• [`03_workflow_vs_agent_vs_swarm_vs_a2a_matrix.md`](cheatsheets/03_workflow_vs_agent_vs_swarm_vs_a2a_matrix.md)<br/>• [`04_antigravity_discovery_precedence_and_20k_budgets.md`](cheatsheets/04_antigravity_discovery_precedence_and_20k_budgets.md)<br/>• [`05_latency_cost_caching_and_model_routing_finops.md`](cheatsheets/05_latency_cost_caching_and_model_routing_finops.md)<br/>• [`06_owasp_agentic_top_10_and_defense_matrix.md`](cheatsheets/06_owasp_agentic_top_10_and_defense_matrix.md) |
| **[`lectures/`](lectures/01_prompt_and_context_engineering_at_scale.md)** | • [`01_prompt_and_context_engineering_at_scale.md`](lectures/01_prompt_and_context_engineering_at_scale.md)<br/>• [`02_agentic_workflows_subagents_swarms_and_protocols.md`](lectures/02_agentic_workflows_subagents_swarms_and_protocols.md)<br/>• [`03_agent_skills_standard_and_progressive_disclosure.md`](lectures/03_agent_skills_standard_and_progressive_disclosure.md)<br/>• [`04_harness_engineering_and_antigravity_internals.md`](lectures/04_harness_engineering_and_antigravity_internals.md)<br/>• [`05_mcp_servers_transports_and_enterprise_governance.md`](lectures/05_mcp_servers_transports_and_enterprise_governance.md)<br/>• [`06_architecting_ai_native_applications_and_pareto_tradeoffs.md`](lectures/06_architecting_ai_native_applications_and_pareto_tradeoffs.md) |
| **[`slides/`](slides/deck_01_prompts_agents_and_skills.md)** | • [`deck_01_prompts_agents_and_skills.md`](slides/deck_01_prompts_agents_and_skills.md)<br/>• [`deck_02_antigravity_harness_mcp_and_architecture.md`](slides/deck_02_antigravity_harness_mcp_and_architecture.md) |
| **[`harness_pack/`](harness_pack/README.md)** | Installable Antigravity Plugin (`plugin.json`), Rules (`AGENTS.md`, `01-mcp-and-security-gate.md`), 3 `SKILL.md` bundles (`architecture-adr-auditor`, `mcp-schema-slimmer`, `release-readiness-gate`), 6-event `hooks.json` + 4 Python hook handlers, Custom Agent (`architecture-critic.md`), Runnable UI Sidecar (`sidecars/harness_inspector/`), and Dual-Transport `FastMCP` Server (`mcp_server/server.py`). |

---

## 🧭 Complete 6-Module, 24-Sub-Module Lesson Catalog

| Module | Sub-Module Lesson | Core Engineering Build & Quantitative Tradeoffs |
| :--- | :--- | :--- |
| **[Module 01: Prompt & Context Systems](01-prompt-and-context-systems/README.md)** | [`01_system_prompts_as_code_and_kv_prefix_layout`](01-prompt-and-context-systems/01_system_prompts_as_code_and_kv_prefix_layout/README.md) | Static-prefix-first prompt compiler + 64-token KV-cache block hash simulator (`>85%` hit rate vs. `0%` when top-of-prompt timestamps mutate). |
| | [`02_structured_outputs_tool_schemas_and_modes`](01-prompt-and-context-systems/02_structured_outputs_tool_schemas_and_modes/README.md) | Pydantic v2 grammar-constrained outputs (`response_schema`), docstring tool engineering, `AUTO`/`ANY`/`NONE`/`VALIDATED` modes, and debiased rubric judges. |
| | [`03_context_window_budgeting_rot_and_compaction`](01-prompt-and-context-systems/03_context_window_budgeting_rot_and_compaction/README.md) | Authoritative state vs. LLM context projection, lost-in-the-middle recall curves, `EventsCompactionConfig` vs. reversible artifact pointer offloading. |
| | [`04_prompt_injection_spotlighting_and_model_armor`](01-prompt-and-context-systems/04_prompt_injection_spotlighting_and_model_armor/README.md) | Nonce spotlighting delimiters, CaMeL-style capability taint tracking on side-effect tools, and Model Armor (`INSPECT_AND_BLOCK`, `FAIL_CLOSED`). |
| **[Module 02: Agentic Workflows, Swarms & Topologies](02-agentic-workflows-swarms-and-topologies/README.md)** | [`01_deterministic_workflows_vs_autonomous_agents`](02-agentic-workflows-swarms-and-topologies/01_deterministic_workflows_vs_autonomous_agents/README.md) | Pure Python vs. ADK 2.x graph `Workflow` vs. bounded ReAct `LlmAgent`; compounding error $p^k$ math and SHA-256 idempotency keys. |
| | [`02_subagents_context_isolation_and_workspaces`](02-agentic-workflows-swarms-and-topologies/02_subagents_context_isolation_and_workspaces/README.md) | Monolithic vs. delegated subagent context isolation, model tiering (`gemini-3.5-flash-lite` $\to$ `gemini-3.8-flash` $\to$ `gemini-4-argon`), `inherit`/`share`/`branch` workspaces, and Multi-Model Best-of-N routing (`invoke_subagent` branch race vs. Agent Manager `/fork` + `New Worktree Mode` + Split View). |
| | [`03_programmatic_workflows_swarms_and_hitl`](02-agentic-workflows-swarms-and-topologies/03_programmatic_workflows_swarms_and_hitl/README.md) | Antigravity `run_workflow` (`parallel`, `race`, `retry`, `best_of`, `verify`), sensor-gated Multi-Model Best-of-N evaluation (`flipEnabled` debiasing + FinOps tie-breaking), shared-board `swarm` + stall monitor, and `RequestInput`/`Approval` HITL caps. |
| | [`04_cross_runtime_a2a_agent_cards_and_a2ui`](02-agentic-workflows-swarms-and-topologies/04_cross_runtime_a2a_agent_cards_and_a2ui/README.md) | Distributed **A2A** (`AgentCard`, SPIFFE IAM) + declarative **A2UI (`v0.8`/`v0.9`)** Basic (`Row`, `Column`, `Card`, `Modal`, `Tabs`, `ChoicePicker`) & Material catalogs. |
| **[Module 03: Agent Skills (`SKILL.md`) & Progressive Disclosure](03-agent-skills-and-progressive-disclosure/README.md)** | [`01_agent_skills_standard_and_progressive_disclosure`](03-agent-skills-and-progressive-disclosure/01_agent_skills_standard_and_progressive_disclosure/README.md) | `agentskills.io` & Skill Registry spec validator (`.zip < 10 MB`, ratio `<= 100`, `0` symlinks) + 3-level progressive disclosure saving `>90%` startup tokens. |
| | [`02_authoring_skill_md_migrating_workflows_and_routing`](03-agent-skills-and-progressive-disclosure/02_authoring_skill_md_migrating_workflows_and_routing/README.md) | Idempotent `.agents/workflows/*.md` $\to$ `SKILL.md` converter + 50-prompt `description` routing precision/recall confusion-matrix evaluator. |
| | [`03_executable_skills_adk_skill_toolset_and_sandboxing`](03-agent-skills-and-progressive-disclosure/03_executable_skills_adk_skill_toolset_and_sandboxing/README.md) | Wiring `harness_pack/skills/` into ADK `SkillToolset` (`list_skills`, `load_skill`, `load_skill_resource`, `run_skill_script`), `agent_skill` `BUILD` rules, and Agent Sandbox microVMs. |
| | [`04_governing_skills_and_tainted_context_defense`](03-agent-skills-and-progressive-disclosure/04_governing_skills_and_tainted_context_defense/README.md) | Semantic Governance Policy Engine Natural Language Constraints (`DRY_RUN` rollout $\to$ `DENY` on `load_skill` when session history is tainted). |
| **[Module 04: Harness Engineering & Google Antigravity](04-harness-engineering-and-antigravity/README.md)** | [`01_cybernetic_harness_guides_and_sensors`](04-harness-engineering-and-antigravity/01_cybernetic_harness_guides_and_sensors/README.md) | Feed-forward **Guides** + feedback **Sensors**: AST architectural linters emitting structured remediation hints for closed-loop self-correction. |
| | [`02_antigravity_rules_hierarchy_and_20k_budget`](04-harness-engineering-and-antigravity/02_antigravity_rules_hierarchy_and_20k_budget/README.md) | Antigravity's 7-level discovery hierarchy, `always_on` vs. `model_decision`, `24 KB` file cap, and `20,000`-token `defaultRulesBudget` pointer demotion. |
| | [`03_lifecycle_hooks_deterministic_guardrails`](04-harness-engineering-and-antigravity/03_lifecycle_hooks_deterministic_guardrails/README.md) | Executable `hooks.json` handlers across all 6 events (`SessionStart`, `PreToolUse`, `PostToolUse`, `PreInvocation`, `PostInvocation`, `Stop`) + prefix-matchable command lints. |
| | [`04_custom_agents_plugins_sidecars_and_agentapi`](04-harness-engineering-and-antigravity/04_custom_agents_plugins_sidecars_and_agentapi/README.md) | Markdown (`# ` H1 split) vs. Declarative custom agents, `plugin.json` collision rules, and runnable AuxPane **UI Sidecars** (`sidecar.json` + `ANTIGRAVITY_SIDECAR_WEB_PORT` + `agentapi`). |
| **[Module 05: MCP Servers & Tool Architecture](05-mcp-servers-and-tool-architecture/README.md)** | [`01_mcp_protocol_primitives_tools_resources_prompts`](05-mcp-servers-and-tool-architecture/01_mcp_protocol_primitives_tools_resources_prompts/README.md) | Building `harness_pack/mcp_server/server.py` with `FastMCP` across **Tools**, **Resources**, **Prompts**, **Roots**, **Sampling**, and **Elicitation**. |
| | [`02_mcp_transports_stdio_vs_streamable_http`](05-mcp-servers-and-tool-architecture/02_mcp_transports_stdio_vs_streamable_http/README.md) | Local `stdio` (`<1 ms`) vs. **Stateless Streamable HTTP** (`2026-07-28` spec: `/mcp`, `Mcp-Name`, `Mcp-Param-Region`, `MCP-Protocol-Version`, `Mcp-Method`) + `mcp_config.json`. |
| | [`03_cli_vs_skills_vs_eager_mcp_vs_lazy_mcp_benchmark`](05-mcp-servers-and-tool-architecture/03_cli_vs_skills_vs_eager_mcp_vs_lazy_mcp_benchmark/README.md) | **4-Way Head-to-Head Benchmark**: Sandboxed CLI + Unix pipes (`~140` tok) vs. `SKILL.md` (`~168` tok) vs. Eager 40-tool MCP (`32.4k` tok) vs. Lazy MCP (`call_mcp_tool`, `~640` tok). |
| | [`04_enterprise_mcp_security_federated_query_and_gateway`](05-mcp-servers-and-tool-architecture/04_enterprise_mcp_security_federated_query_and_gateway/README.md) | Defending against tool poisoning, post-approval rug pulls & confused-deputy attacks via OAuth 2.1 elicitation, **Federated Query Mode**, and **Agent Gateway** SPIFFE ABAC. |
| **[Module 06: AI-Native Apps, Tradeoffs & Capstone](06-ai-native-architecture-tradeoffs-and-capstone/README.md)** | [`01_ai_native_four_plane_architecture_and_boundaries`](06-ai-native-architecture-tradeoffs-and-capstone/01_ai_native_four_plane_architecture_and_boundaries/README.md) | Designing the 4-plane AI-native stack, pushing determinism to boundaries, decoupling SQLite/Cloud SQL state from LLM context, and reversible diffs. |
| | [`02_pareto_tradeoff_simulator_latency_cost_reliability`](06-ai-native-architecture-tradeoffs-and-capstone/02_pareto_tradeoff_simulator_latency_cost_reliability/README.md) | **8-Primitive Decision Matrix + Multi-Objective Pareto Simulator** balancing p99 latency, monthly USD token cost, determinism, blast radius, and $p^k$ pass rate. |
| | [`03_observability_transcripts_owasp_and_eval_flywheel`](06-ai-native-architecture-tradeoffs-and-capstone/03_observability_transcripts_owasp_and_eval_flywheel/README.md) | Auditing `.system_generated/logs/transcript.jsonl`, OpenTelemetry GenAI spans (`assistToken`), OWASP Agentic Top 10 (`ASI02/03/08/10`), and CI trajectory gates. |
| | [`04_capstone_specforge_ai_native_architecture_studio`](06-ai-native-architecture-tradeoffs-and-capstone/04_capstone_specforge_ai_native_architecture_studio/README.md) | **Full-Stack Capstone — SpecForge AI-Native Architecture Studio (`127.0.0.1:8088`):** FastAPI + interactive Web Workbench uniting all 8 primitives, `harness_pack/`, and Pareto Explorer (`0` native browser alerts). |

---

## 🚀 Quickstart & Verification Commands

```bash
# 1. Open the Master Setup & Compass Notebook
#    workshops/ai-native-harness-engineering/00_setup_and_harness_compass.ipynb

# 2. Run any lesson's deterministic local simulation (<2s, $0 cost)
workshops/ai-native-harness-engineering/.venv/bin/python \
  workshops/ai-native-harness-engineering/01-prompt-and-context-systems/01_system_prompts_as_code_and_kv_prefix_layout/demo.py --dry-run

# 3. Launch the SpecForge AI-Native Architecture Studio Capstone Web App (Cloudtop port 8088)
workshops/ai-native-harness-engineering/.venv/bin/python \
  workshops/ai-native-harness-engineering/06-ai-native-architecture-tradeoffs-and-capstone/04_capstone_specforge_ai_native_architecture_studio/app/server.py

# 4. Run the full workshop contract & protocol verification suite
workshops/ai-native-harness-engineering/.venv/bin/python \
  workshops/ai-native-harness-engineering/data/verify_all_harness_lessons.py
```
