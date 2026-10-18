# 📚 Lesson: Progressive Domain Knowledge with `SkillToolset`

> ⏱️ **Estimated Time:** 25 mins | 📊 **Level:** Advanced | 💰 **Cost:** Free Tier / Vertex AI

## 💡 Why This Matters

Stuffing dozens of operational runbooks into an agent's static system prompt wastes tokens and degrades instruction-following accuracy. ADK's **`SkillToolset`** implements **progressive disclosure** over standard `SKILL.md` bundles:
- **Level 1 (Metadata):** Only compact skill names and descriptions are visible initially (`list_skills`).
- **Level 2 (Instructions):** The agent calls `load_skill` on demand when a user request matches a skill's domain.
- **Level 3 (References):** The agent calls `load_skill_resource` to read detailed reference files (`references/slo_policy.md`) only when needed.

> [!CAUTION]
> **Security Best Practice:** Keep skills declarative (`SKILL.md` + `references/*.md`). Never wire `UnsafeLocalCodeExecutor` into `SkillToolset` in untrusted or multi-user environments; if script execution is required, use Vertex AI Agent Sandbox.

## 🌟 Architecture & Flow

```mermaid
flowchart LR
    Agent["SreRunbookAgent"] --> ST["SkillToolset"]
    ST --> L1["Level 1: list_skills()<br/>(Name & Description)"]
    ST --> L2["Level 2: load_skill('sre-runbook-skill')<br/>(SKILL.md Body)"]
    ST --> L3["Level 3: load_skill_resource('references/slo_policy.md')<br/>(Deep Policy Reference)"]
```

## 🚀 How to Run

```bash
cd workshops/google-adk-advanced/skills_00_skill_toolset
uv run python agent_noweb.py --offline
```

## 📚 Official Documentation & References

- [Google ADK Skills & SkillToolset](https://adk.dev/skills/)
