# 06.1 — Authoring & Installing OKF Skills

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [05 ⚡ Model Context Protocol (MCP) and Agent2Agent (A2A)](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb) · **Module Hub:** [Module 06 — Skills, Reference Agent & Ecosystems](../README.md) · **Lecture:** [Lecture 06](../../lectures/06_skills_reference_agent_and_ecosystems.md) · **ADR:** [ADR-06](../../architectures/06_adr_skills_ossie_and_ssrf_web_ingestion.md)

Giving an AI coding agent access to an Open Knowledge Format (OKF v0.3) directory is rarely enough on its own: without structured procedural guidance and deterministic verification tools, models forget YAML 1.2 quoting rules, misclassify `team:` sign-offs as `human-reviewed`, or read every file in the directory instead of traversing `index.md` progressively.

**Agent Skills (`SKILL.md` + `references/` + `scripts/`)** close that gap by packaging repeatable procedures alongside deterministic Python CLIs. This lesson dissects Workshop #14's two freshly authored Apache-2.0 skills — **`skills/okf-bundle-author/`** and **`skills/okf-trust-consumer/`** — contrasts them with upstream `skills/okf-generate/` and `skills/okf-consume/`, covers cross-platform skill installation (`agy plugin install`, Claude Code, Codex CLI), and clarifies bundle discovery conventions including `AGENTS.md`, `llms.txt`, and `.well-known/okf`.

## 🧠 Intuition First

Think of the three open Markdown standards in an AI-native repository as a cleanly separated control plane (complementing [Workshop #11 — AI-Native Harness Engineering](../../../ai-native-harness-engineering/README.md)):

1. **`AGENTS.md` (*How to act*):** Repo-wide boundaries, safety policies, build commands, and explicit pointers to where knowledge bundles live.
2. **`SKILL.md` (*How to perform a task*):** On-demand procedural workflows paired with deterministic scripts (`scripts/validate.py`, `scripts/scan.py`) loaded only when a trigger matches.
3. **OKF v0.3 Bundle (*What exists and what we know*):** Versioned tables, metrics, policies, trust tiers, freshness deadlines, and `Attested Computation` contracts.

Why keep validation and scanning inside **deterministic `scripts/` wrappers** instead of asking the LLM to "mentally lint" YAML frontmatter? Because an LLM checking $N$ files probabilistically with per-file accuracy $p = 0.96$ achieves joint bundle reliability $p^N$, whereas a deterministic validator achieves $1.0$:

$$P_{\text{LLM-all-clean}}(N) = p^{N} \quad \xrightarrow{N = 25, p = 0.96} \quad 0.96^{25} \approx 0.36 \quad \text{vs.} \quad P_{\text{deterministic}} = 1.0$$

```python
prob_llm_25_files = round(0.96 ** 25, 3)  # 0.360 -> 64% chance of missing >= 1 error
prob_validate_py = 1.0                    # Deterministic Python AST/YAML 1.2 check
```

Delegating conformance checks to `skills/okf-bundle-author/scripts/validate.py` (`okf_lab.validator.main`) and progressive scanning to `skills/okf-trust-consumer/scripts/scan.py` (`okf_lab.scanner.main`) keeps prose crisp while guaranteeing `100%` reproducible enforcement.

## Skill Packaging, Discovery & Clean Namespace Architecture

```mermaid
flowchart TB
    HARNESS["Harness Entrypoint: AGENTS.md or llms.txt (Explicit Bundle Pointer)"] --> DISCOVER["Skill Discovery (~/.agents/skills or Plugin Manager)"]
    DISCOVER --> S1["Fresh Apache-2.0 Skill: skills/okf-bundle-author/"]
    DISCOVER --> S2["Fresh Apache-2.0 Skill: skills/okf-trust-consumer/"]
    S1 --> R1["references/spec-rules.md + scripts/validate.py"]
    S2 --> R2["references/trust-and-attestation.md + scripts/scan.py"]
    R1 --> V["okf_lab.validator.main (E*, W120, I204, --strict)"]
    R2 --> SC["okf_lab.scanner.main (7 Flags + --budget)"]
    V --> B["OKF v0.3 Bundle (data/bundles/acme_retail_v03/)"]
    SC --> B
```

### Fresh Apache-2.0 Workshop Skills vs. Upstream Reference Skills

To maintain clean personal Apache-2.0 provenance (`Copyright 2026 Eri Santos`) and prevent plugin namespace collisions if a learner installs the upstream canonical repository alongside this workshop, Workshop #14 authors two distinct, collision-free skills:

| Skill Package | Authorship & License | Trigger & Scope | Bundled Reference & Script |
| :--- | :--- | :--- | :--- |
| **`skills/okf-bundle-author/`** | Freshly authored (Workshop #14, Apache-2.0) | Authoring, migrating (`v0.2`↔`v0.3`), and validating OKF v0.3 bundles | `references/spec-rules.md` · `scripts/validate.py` -> `okf_lab.validator.main` |
| **`skills/okf-trust-consumer/`** | Freshly authored (Workshop #14, Apache-2.0) | Progressive disclosure, trust derivation (`team:` -> `machine-confirmed`), conflict resolution, fail-closed attestation | `references/trust-and-attestation.md` · `scripts/scan.py` -> `okf_lab.scanner.main` |
| Upstream `skills/okf-generate/` *(reference only)* | Upstream `open-knowledge-format` repo | Upstream third-party bundle generator prompt + templates | Referenced via official URL (`github.com/open-knowledge-format/...`) |
| Upstream `skills/okf-consume/` *(reference only)* | Upstream `open-knowledge-format` repo | Upstream third-party bundle consumer prompt + trust rules | Referenced via official URL (`github.com/open-knowledge-format/...`) |

### Cross-Platform Installation & Discovery Conventions

Teams distribute OKF skills across AI coding assistants without piped shell scripts or unpinned third-party runners:

| Platform / Agent | Standard Installation Pattern | Scope / Notes |
| :--- | :--- | :--- |
| **Google Antigravity CLI (`1.3.2+`)** | `agy plugin install https://github.com/open-knowledge-format/open-knowledge-format` (or copy local skill folder into `~/.agents/skills/`) | Exposes `SKILL.md` frontmatter triggers + bundled `scripts/` |
| **Claude Code** | `/plugin marketplace add open-knowledge-format/open-knowledge-format` or project `.claude/skills/` | Loads `name`/`description` metadata first; reads body on match |
| **Codex CLI** | `codex plugin add` or local `.agents/skills/` folder copy | Follows the open `SKILL.md` + `scripts/` convention |
| **Workshop Local Verification** | Direct Python invocation (`uv run python skills/okf-bundle-author/scripts/validate.py ...`) | Zero external network or package-manager downloads required |

> [!NOTE]
> **Explicit Discovery vs. `.well-known/okf`:** Per [`okf.md/faq`](https://okf.md/faq), **`.well-known/okf` is a non-standardized community convention** — it is **not** a normative requirement in `SPEC.md`. In OKF v0.3, bundle discovery is intentionally explicit: declare bundle paths in `AGENTS.md`, expose a `# Knowledge` section in `llms.txt`, or point agents to hosted Knowledge Catalog Remote MCP endpoints (`05.4`).

## Hands-On Walkthrough

Run [`demo.py`](./demo.py) in default `--dry-run` mode to audit both workshop skills and verify their deterministic tooling offline:

1. **Skill Structure & Frontmatter Audit:** Parse `skills/okf-bundle-author/SKILL.md` and `skills/okf-trust-consumer/SKILL.md` with `YAML12SafeLoader`, checking required `name` and `description` keys, verifying `name` matches the directory slug, confirming zero collision with upstream `okf-generate`/`okf-consume`, and confirming `references/` and `scripts/` files exist.
2. **Deterministic Delegation Check:** Verify `scripts/validate.py` delegates cleanly to `okf_lab.validator.main` and `scripts/scan.py` delegates cleanly to `okf_lab.scanner.main`, then run both functions directly against `data/bundles/acme_retail_v03/`.
3. **Discovery Convention Matrix:** Emit an explicit discovery manifest comparing `AGENTS.md`, `llms.txt`, MCP config, and non-standardized `.well-known/okf`.

### Expected `--dry-run` Output Shape

```json
{
  "lesson": "06.1_authoring_and_installing_okf_skills",
  "dry_run": true,
  "skills_audited": [
    {
      "directory": "okf-bundle-author",
      "name": "okf-bundle-author",
      "name_matches_dir": true,
      "collision_free_vs_upstream": true,
      "references": ["spec-rules.md"],
      "scripts": ["validate.py"]
    },
    {
      "directory": "okf-trust-consumer",
      "name": "okf-trust-consumer",
      "name_matches_dir": true,
      "collision_free_vs_upstream": true,
      "references": ["trust-and-attestation.md"],
      "scripts": ["scan.py"]
    }
  ],
  "deterministic_backends": {
    "validator_ok": true,
    "validator_concepts": 9,
    "scanner_current_concepts": 8
  }
}
```

### Skill Authoring Hygiene Checklist

Before sharing a custom OKF Agent Skill across engineering teams, confirm four invariants:

1. **Unique slug & YAML 1.2 frontmatter:** Ensure `name` matches the skill folder name and avoids colliding with upstream `okf-generate` or `okf-consume`.
2. **Thin deterministic scripts:** Delegate validation and scanning to tested library modules (`okf_lab.validator.main`, `okf_lab.scanner.main`) rather than duplicating regex parsers inside `SKILL.md`.
3. **Explicit bundle discovery:** Document exact bundle paths in `AGENTS.md`, `llms.txt`, or MCP config rather than assuming `.well-known/okf` auto-discovery.
4. **Clean supply chain:** Avoid unpinned remote package runners or piped shell commands inside skill instructions.

### Commands

```bash
cd workshops/open-knowledge-format

# 1. Run Lesson 06.1 skill packaging and discovery audit offline
uv run python 06_skills_reference_agent_and_ecosystems/06.1_authoring_and_installing_okf_skills/demo.py --dry-run

# 2. Run the bundled skill CLI wrappers directly against acme_retail_v03
uv run python skills/okf-bundle-author/scripts/validate.py data/bundles/acme_retail_v03 --json
uv run python skills/okf-trust-consumer/scripts/scan.py data/bundles/acme_retail_v03 --current --budget 4000 --json

# 3. Verify exercise starter and run reference solution
uv run python 06_skills_reference_agent_and_ecosystems/06.1_authoring_and_installing_okf_skills/exercise.py
uv run python 06_skills_reference_agent_and_ecosystems/06.1_authoring_and_installing_okf_skills/solution.py --dry-run
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive five-runtime notebook walkthrough.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `audit_skill_package(skill_dir)` — verify `SKILL.md` has valid YAML 1.2 frontmatter (`name` matches folder name, non-empty `description`), check that `name` does not collide with `{"okf-generate", "okf-consume"}`, and confirm both `references/` and `scripts/` contain expected files.
2. `build_discovery_manifest(bundle_rel_path)` — return structured entries for `AGENTS.md`, `llms.txt`, `mcp_config`, and `.well-known/okf` with `"standardized": False` explicitly set on `.well-known/okf`.
3. `verify_skill_scripts_against_bundle(bundle_root)` — run `validate_bundle(bundle_root, strict=False)` and `scan_bundle(bundle_root, current_only=True)` to confirm the skill-backed checks pass cleanly on `acme_retail_v03`.

Compare your solution against [`solution.py`](./solution.py).

## 💥 Break-It & Packaging Traps

| Failure Mode | Broken Practice | Consequence | Guardrail |
| :--- | :--- | :--- | :--- |
| **Plugin Name Collision** | Naming local teaching skills `okf-generate` or `okf-consume` | Shadows upstream skills and blurs copyright provenance | Use distinct collision-free slugs (`okf-bundle-author`, `okf-trust-consumer`) |
| **Prose-Only Validation** | Removing `scripts/validate.py` and asking the LLM to check YAML 1.2 manually | Misses PyYAML 1.1 booleans, broken links, and `I204` recency drift (`0.96^25` reliability) | Pair every `SKILL.md` with deterministic Python CLI wrappers |
| **Over-Reliance on `.well-known/okf`** | Assuming every agent automatically probes `/.well-known/okf` | Agent never finds the bundle because `.well-known/okf` is non-standardized per `okf.md/faq` | Declare bundle paths explicitly in `AGENTS.md`, `llms.txt`, or MCP configs |
| **Unverified Remote Installers** | Embedding unpinned package-runner commands or piped shell installers inside `SKILL.md` | Supply-chain execution risk (`CWE-829`) on learner machines | Distribute skills via pinned Git plugin URLs or verified local directory copies |

## Key Takeaways

- Separate **how to act** (`AGENTS.md`), **how to perform a task** (`SKILL.md` + deterministic `scripts/`), and **what we know** (OKF v0.3 bundles).
- Keep freshly authored skills (`okf-bundle-author`, `okf-trust-consumer`) cleanly named and backed by `okf_lab.validator` and `okf_lab.scanner`.
- Treat `.well-known/okf` strictly as an optional community convention (`okf.md/faq`), relying on explicit `AGENTS.md`, `llms.txt`, or MCP wiring for reliable discovery.

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| OKF Skills & Discovery FAQ | [OKF Skills (`okf.md/skill`)](https://okf.md/skill) · [OKF FAQ (`okf.md/faq`)](https://okf.md/faq) |
| Upstream Reference Skills | [`skills/okf-generate/SKILL.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-generate/SKILL.md) · [`skills/okf-consume/SKILL.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-consume/SKILL.md) |
| Antigravity CLI Context Testing | [Use Antigravity CLI Agent to Test Data Context](https://docs.cloud.google.com/knowledge-catalog/docs/use-antigravity-cli-agent-to-test-data-context) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
