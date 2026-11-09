# GCP AI Engineering — Gemini Context & Workspace Rules (`GEMINI.md`)

Welcome to the **`gcp-ai-engineering`** repository. This file serves as the primary Gemini context entrypoint and imports the modular rule files located in [`.gemini/rules/`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/rules/).

@.gemini/rules/01-agentic-workflow-and-planning.md
@.gemini/rules/02-grounding-and-notebooklm.md
@.gemini/rules/02b-cloud-security-spark-and-github-notebooklm.md
@.gemini/rules/02c-cloud-ai-ml-and-data-notebooklm.md
@.gemini/rules/03-python-ml-and-data-standards.md
@.gemini/rules/04-cloudtop-and-ui-standards.md

---

## Quick-Reference Executive Rules Summary

1. **Always Plan First & Ask Clarifying Questions:**
   - Ask clarifying questions before creating a plan if requirements are underspecified.
   - Feel free to run read-only commands and create/execute diagnostic scripts in `scratch/` before presenting a plan.
   - **Never execute a plan without explicit user approval**, unless the user explicitly asks to *"create the plan and execute"* in the same prompt.
   - Every plan must follow the **8-Part Plan Anatomy** in [`.gemini/rules/01-agentic-workflow-and-planning.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/rules/01-agentic-workflow-and-planning.md) with granular phases and a **Test Plan at the end of every phase**.
2. **3-Tier Grounding Hierarchy & NotebookLM Skill:**
   - **Tier 1:** Query the user's **NotebookLM** knowledge base via the `notebooklm` skill ([`SKILL.md`](file:///usr/local/google/home/erisantos/.gemini/config/skills/notebooklm/SKILL.md)).
   - **Tier 2:** Fall back to Official Documentation / Web Search.
   - **Tier 3:** Fall back to Pre-Training Memory.
   - Always include a **Source Attribution & Grounding Status** block in every plan and display a prominent `> [!WARNING] NotebookLM Grounding Unavailable` banner if NotebookLM auth is expired.
3. **Website URL Extraction (`wget-url-extractor`) & Notebook Scaffolding (`repo-notebook-creator`) Skills:**
   - When given a website/documentation base URL (e.g., `https://docs.cloud.google.com/bigquery/docs/`) to extract sub-page URLs into JSON for building NotebookLMs, use [`.gemini/skills/wget-url-extractor/SKILL.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/skills/wget-url-extractor/SKILL.md).
   - When creating or upgrading `.ipynb` notebooks across `learning/`, `workshops/`, or `demos/`, use [`.gemini/skills/repo-notebook-creator/SKILL.md`](file:///usr/local/google/home/erisantos/repos-dev/gcp-ai-engineering/.gemini/skills/repo-notebook-creator/SKILL.md) (`scaffold_notebook.py`) to stamp the collapsed Apache-2.0 `Cell 0` license, Eri Santos + LinkedIn attribution, tiered GCP launch badges, guarded Colab bootstrap, and `Q1`–`Q17` quality gates.
4. **Cloudtop, VS Code & UI Rules:**
   - Bind web/dev servers to `127.0.0.1` on explicit unprivileged ports (`8000`–`8999`, `5173`, `8501`) for automatic VS Code Remote SSH port forwarding.
   - **Never use browser native alerts** (`window.alert()`, `window.confirm()`, `window.prompt()`) for feedback messages.
