---
description: Core agentic engineering workflow, pre-plan clarifying questions, scratch script diagnostics, strict approval gate, and mandatory 8-part granular phased plan format.
trigger: always_on
---

# 01 — Agentic Workflow & Planning Protocol

This rule defines the mandatory planning and execution discipline for any AI coding agent operating in the `gcp-ai-engineering` repository.

## 1. Pre-Plan Clarifying Questions
- Before writing an implementation plan for any non-trivial or underspecified task, **ask concise, targeted clarifying questions** (via `ask_question` or direct response) so you can design the highest-precision plan possible.
- Do not guess on ambiguous requirements, user preferences, or architectural trade-offs when a quick question resolves the ambiguity.

## 2. Autonomous Pre-Plan Read-Only Exploration & `scratch/` Diagnostics
- Prior to presenting a plan, the agent is **explicitly authorized and encouraged** to:
  - Execute read-only exploration tools (`view_file`, `grep_search`, `find_by_name`, `list_dir`) and read-only CLI inspection commands (`git status`, `git diff`, `notebooklm list`, `notebooklm ask`, etc.).
  - Create and run temporary diagnostic, benchmarking, or verification scripts inside the conversation's `scratch/` artifact directory to test hypotheses, inspect data schemas, or validate API behavior **before** finalizing the plan.

## 3. Strict Plan-Before-Execution Gate
- **Always create a structured plan before modifying project source files or executing mutating commands.**
- **NEVER execute a plan without explicit user approval**, **UNLESS** the user explicitly instructs you to *"create the plan and execute"* within the same prompt.
- After writing or updating a plan artifact, stop calling mutating tools and wait for the user's review and approval.

## 4. Mandatory 8-Part Plan Anatomy
Every implementation plan MUST contain the following 8 sections:

1. **Source Attribution & Grounding Status:**
   - Explicitly declare which parts of the plan are grounded in **Tier 1 (NotebookLM)**, **Tier 2 (Official Documentation / Web Search)**, or **Tier 3 (Pre-Training Memory)** (see `02-grounding-and-notebooklm.md`).
2. **What We Want to Do:**
   - Clear, concise executive summary of the objective and scope.
3. **How We Want to Do It:**
   - Architectural approach, data flow, and design rationale (using Mermaid diagrams where helpful).
4. **Granular Phased Plan (With Per-Phase Test Plans):**
   - Break the implementation into small, granular, sequential phases so every change is controlled and verifiable.
   - **CRITICAL:** At the end of **EVERY** phase, include an explicit **`Phase N Test Plan`** specifying the exact commands or assertions that must pass before moving to Phase `N+1`.
5. **Files Expected to Change:**
   - Markdown table listing every file path (with clickable `file://` links), action (`Create` / `Modify` / `Delete`), and purpose.
6. **Tests to Verify Changes:**
   - Comprehensive summary of unit, integration, CLI, or notebook validation tests covering the end-to-end work.
7. **Performance, Security, and Scalability Concerns:**
   - Concrete analysis of computational complexity, memory/data leakage risks, credential/cookie security, and scaling bottlenecks.
8. **Limitations of the Solution & Alternative Implementation Suggestions:**
   - Document known edge cases or limitations of the proposed design.
   - Present at least one viable **Alternative Implementation Suggestion** with pros/cons for the user's consideration.
