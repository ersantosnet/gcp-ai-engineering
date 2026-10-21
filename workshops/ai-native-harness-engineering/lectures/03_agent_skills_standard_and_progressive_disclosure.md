# Lecture 03 — The Agent Skills Standard (`SKILL.md`) & 3-Tier Progressive Disclosure

> **Module Alignment:** [Module 03: Agent Skills & Progressive Disclosure](../03-agent-skills-and-progressive-disclosure/README.md)

---

## 1. Why Agent Skills (`SKILL.md`) Replaced Monolithic Prompts and Legacy Workflows

Before `SKILL.md`, teams faced a painful dichotomy:
- **Monolithic System Prompts:** Pasting every team SOP into the system prompt bloated every turn by `20,000+` tokens and caused rules to conflict.
- **Legacy `.agents/workflows/*.md`:** Required the human user to remember and manually type `/slash` commands; the agent could not autonomously discover and chain them when a task evolved mid-turn.

The open **`agentskills.io` & Skill Registry standard** unifies both through **3-Tier Progressive Disclosure**:
1. **Level 1 — Discovery Index (`~40` tokens/skill at Turn 0):** Only `name` (`<= 64` chars, lowercase alphanumeric + hyphens matching the directory name) and `description` (`<= 1024` chars) are loaded into the startup prompt.
2. **Level 2 — Core Instructions (`SKILL.md` body `<= 500,000` chars):** Loaded dynamically via `read_file` or ADK `load_skill` **only** when the user's request matches the skill's description.
3. **Level 3 — Supporting References & Executable Scripts (`references/`, `scripts/`, `assets/`):** Loaded via `load_skill_resource` or executed inside an isolated sandbox via `run_skill_script` only when a specific sub-step requires them.

---

## 2. Skill Registry Archive & Supply-Chain Security Constraints

To prevent zip-bombs, path traversal, and supply-chain injection, production Skill Registries and `agent_skill` `BUILD` rules enforce strict invariants:
- Archive size `< 10 MB` compressed and `< 500 MB` uncompressed (`compression_ratio <= 100`).
- `< 10,000` zip entries, directory nesting `<= 8` levels, `0` symlinks, and `0` `..` relative path traversal segments.
- **Semantic Governance Policy Engine (`DRY_RUN` $\to$ `DENY`):** Blocks dynamic `load_skill` calls whenever conversation history is tainted by untrusted external web or email inputs.
