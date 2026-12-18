# Lesson 01.1 — Why OKF v0.3 & Corpus Taxonomy

Enterprise AI agents routinely fail before running a single query or calling a single API: canonical KPI formulas hide inside chat threads, database schema quirks live in stale wiki pages, and teams paste ten thousand words of unversioned prose into a monolithic system prompt. The **Open Knowledge Format (OKF) v0.3** replaces ad-hoc prompt walls with plain UTF-8 Markdown files, strict YAML 1.2 frontmatter, an open concept type system, and five first-class metadata properties that travel cleanly through Git, cloud buckets, or tarballs.

**Foundations Bridge:** [04 · Context Engineering: Token Budgets, Pruning and Sub-Agent Isolation](../../../../learning/12-prompt-and-context-engineering/04_context_engineering.ipynb) explains why decomposing context into structured, selectively loaded units outperforms monolithic prompts on both accuracy and token cost.

## 🧠 Intuition First

Imagine onboarding a senior analytics engineer to Acme Retail on day one. You would never hand them a single 40-page unindexed Word document mixing HR conduct policies, SQL query templates, table schemas, and two-year-old deprecated margin formulas without dates or owners. Instead, a healthy engineering organization separates **three orthogonal kinds of instructions**:

1. **Behavior rules (`AGENTS.md`):** *How should you act?* (Ask before destructive changes, never commit secrets, run tests before merging.)
2. **Repeatable procedures (`SKILL.md`):** *How do you perform a recurring task?* (Validate a bundle, run a safe schema scan, execute a release checklist.)
3. **Organizational facts (OKF v0.3 Bundle):** *What exists and what do we know?* (Which `orders` rows count as net revenue, which four tables make up Gross Margin COGS, who verified the policy, and when it goes stale.)

OKF v0.3 obeys a **zero-ceremony portability** invariant: if you can run `cat` on a file, you can read an OKF concept; if you can run `git clone`, you can distribute an entire knowledge corpus. No proprietary vector store, graph database, or hosted server is required to parse or consume a bundle.

```mermaid
flowchart TB
    subgraph HARNESS["Three Orthogonal Markdown Conventions"]
        AG["AGENTS.md: How to Act (Behavior and Guardrails)"]
        SK["SKILL.md: How to Perform a Task (Procedures and Scripts)"]
        OKF["OKF v0.3 Bundle: What Exists and What We Know (Facts)"]
    end

    OKF --> P1["1. Provenance (generated + sources + footnotes)"]
    OKF --> P2["2. Trust (actor schemes + verified recency)"]
    OKF --> P3["3. Freshness (absolute RFC 3339 stale_after)"]
    OKF --> P4["4. Lifecycle (status + cycle-safe superseded_by)"]
    OKF --> P5["5. Attestation (Attested Computation contracts)"]
    AG & SK & OKF --> AGENT["Grounded AI Agent with Selective Context Loading"]
```

## Plain Markdown + YAML vs. Monolithic Prompts

Packing all organizational knowledge into a single prompt creates four compounding failures compared to an OKF v0.3 corpus:

| Engineering Dimension | Monolithic System Prompt | OKF v0.3 Knowledge Bundle |
| :--- | :--- | :--- |
| **Token Cost at Runtime** | Pays full prompt token cost on every turn regardless of topic | Loads root `index.md` first, pulling only relevant concepts |
| **Ownership & Review** | Single giant blob; hard to assign CODEOWNERS or audit changes | Per-concept files (`tables/orders.md`, `metrics/gross-margin.md`) with `generated` and `verified` metadata |
| **Staleness & Deprecation** | Outdated formulas remain silently active forever | Explicit `stale_after`, `status: deprecated`, and `superseded_by` forwarding |
| **Tool Portability** | Tied to one agent framework or vendor prompt template | Plain UTF-8 Markdown + YAML 1.2 readable by humans, Git, CI, and any agent |

In `data/bundles/acme_retail_v03/`, total prompt overhead for progressive disclosure stays tiny: an agent inspects `index.md` (~1.3 KB) before opening a single `~1.5 KB`–`3.5 KB` concept file rather than loading every table, metric, policy, and computation upfront.

## The Open Type System (`type` Is the Sole Required Key)

A common mistake when designing knowledge formats is inventing a rigid global ontology (`Table`, `Metric`, `Policy`, `Dashboard`) that breaks the moment a team needs `API Endpoint`, `Incident Runbook`, or `Compliance Control`. OKF v0.3 explicitly avoids a closed taxonomy:

- **One Required Key:** Every OKF concept file requires **only** a non-empty `type` string in its YAML 1.2 frontmatter.
- **Open Vocabulary:** Producers freely define domain-specific `type` values (`BigQuery Table`, `Metric`, `Policy`, `Executor Skill`, `Incident Playbook`). Conformant consumers **must** accept unrecognized `type` strings without raising an error.
- **One Normative Type:** Only **`type: Attested Computation`** carries normative contract fields (`runtime`, `parameters`, `computation`, `executor`, `attester`) in `SPEC.md`, covered in Module 04.

```yaml
---
type: Incident Playbook
title: Checkout Latency Spike Triage
description: On-call checklist for diagnosing checkout API p99 latency spikes.
tags:
  - sre
  - checkout
x-sre-tier: sev1
---

# Checkout Latency Spike Triage

Inspect regional load balancer error ratios before failing over traffic.
```

This 10-line document is a 100% conformant OKF v0.3 concept: it declares `type`, adds optional human-readable metadata and a producer extension (`x-sre-tier`), and parses cleanly in `okf_lab.parser.parse_okf_text()`.

## The Five First-Class Properties vs. Explicit Non-Goals

OKF v0.3 concentrates its normative surface on five properties that answer the exact questions AI agents cannot safely guess from raw prose:

| Property | Frontmatter Surface | What It Prevents | Covered Deeply In |
| :--- | :--- | :--- | :--- |
| **1. Provenance** | `generated`, `sources[]`, `usage_window`, `[^id]` footnotes | Unattributable facts and opaque LLM confidence scores | Lesson `02.1` |
| **2. Trust** | `verified[]`, `<scheme>:<id>` actors, recency rule | Stale human sign-offs surviving substantive edits | Lesson `02.2` |
| **3. Freshness** | `stale_after` (RFC 3339) | Silently serving expired accounting or pricing rules | Lesson `02.3` |
| **4. Lifecycle** | `status`, `superseded_by` | Citing retired formulas alongside replacements | Lessons `02.3`–`02.4` |
| **5. Attestation** | `type: Attested Computation`, `runtime`, `executor`, `attester` | Hallucinated SQL joins and spoofed analytical figures | Module `04` |

Equally important are OKF v0.3's **explicit non-goals** (`SPEC.md` §12):

1. **No Closed Type Registry:** OKF does not govern a central list of allowed concept types.
2. **No Mandatory Runtime or Vector Store:** Bundles require zero database, server, or embedding index to exist or validate.
3. **No Replacement for Physical Wire Schemas:** Keep Protobuf, Avro, JSON Schema, and OpenAPI for wire serialization; OKF explains *semantics, caveats, and business context* around those assets.
4. **No Standardized Attester ABI or Typed Graph Schema in v0.3:** Sandboxing, attestation caching, and typed relationship edges remain intentionally deferred so the core format stays simple and durable.

## Code Walkthrough (`okf_lab.parser`, `okf_lab.scanner`, `okf_lab.validator`)

Inspecting `data/bundles/acme_retail_v03/` with `okf_lab` demonstrates the open type system and minimal concept creation in a few lines of Python:

```python
from pathlib import Path
from okf_lab.parser import dump_okf_document, parse_okf_text
from okf_lab.scanner import scan_bundle
from okf_lab.validator import validate_bundle

bundle = Path("data/bundles/acme_retail_v03")
entries = scan_bundle(bundle)
types = sorted({entry.type for entry in entries})
print("Discovered open concept types:", types)

minimal_md = dump_okf_document(
    {"type": "API Endpoint", "title": "Orders v2 Checkout", "x-team-owner": "commerce"},
    "# Orders v2 Checkout\n\nAccepts idempotent checkout payloads.\n",
)
doc = parse_okf_text(minimal_md, path=bundle / "apis/checkout.md", bundle_root=bundle)
print("Parsed kind:", doc.kind, "| concept_id:", doc.concept_id)

report = validate_bundle(bundle, strict=False)
print("Default conformance ok:", report.ok, "| concepts:", report.concept_count)
```

## 💥 Break-It Lab: What Happens Without `type:`?

A frequent onboarding misconception is assuming every `.md` file with YAML frontmatter is automatically an OKF concept. Run the Break-It check inside `demo.py` to verify three real edge cases:

1. **Frontmatter Without `type`:** A file carrying `title:` and `tags:` but omitting `type:` is classified as `non_concept` (not `concept`) and emits warning **`W120`** during validation (`ok=True` in default mode, `ok=False` under `--strict`).
2. **Monolithic Unstructured Markdown:** A plain `README.md` with zero frontmatter stays safely readable by humans without crashing the parser—`validate_bundle(strict=False)` skips it with `W120` rather than rejecting the repository.
3. **Custom Domain Type Acceptance:** Adding a brand-new `type: Incident Runbook` file into a temporary copy of the bundle validates with **zero errors and zero warnings**, proving OKF's open type system works out of the box.

## Design Checklist: Choosing OKF vs. `AGENTS.md` vs. `SKILL.md`

Before adding a new Markdown file to a repository, run this three-question placement check:

| Question | If Yes, Put It In | Concrete Acme Retail Example |
| :--- | :--- | :--- |
| Does this rule constrain *how the agent behaves* across every task? | `AGENTS.md` | "Never commit `.env`; never run unparameterized SQL." |
| Does this document describe *step-by-step commands or scripts* for a repeatable job? | `SKILL.md` | `skills/okf-bundle-author/SKILL.md` + `scripts/validate.py` |
| Does this document state *what exists or what is true* about data, metrics, policies, or APIs? | **OKF v0.3 Bundle** | `tables/orders.md`, `metrics/gross-margin.md`, `policies/margin-standard.md` |

Keeping those three layers cleanly separated lets you update a finance policy in Git without editing agent system prompts, and lets multiple agents (ADK, CLI coding agents, BI assistants) share the exact same factual bundle.

## Lesson Files & Hands-On Commands

| File | Role |
| :--- | :--- |
| [`demo.py`](./demo.py) | Profiles `acme_retail_v03` open concept taxonomy, measures root-index vs. full-bundle character footprint, tests minimal custom `type` parsing, and runs the missing-`type` Break-It lab offline. |
| [`demo.ipynb`](./demo.ipynb) | Five-badge portable notebook interactively inspecting `acme_retail_v03`, contrasting OKF vs. `AGENTS.md`/`SKILL.md`, and testing custom domain concept types. |
| [`exercise.py`](./exercise.py) | Learner starter stubs for `summarize_corpus_taxonomy`, `build_minimal_concept_doc`, and `audit_open_type_compatibility`. |
| [`solution.py`](./solution.py) | Complete reference solution passing all offline assertions (`--dry-run` default). |

```bash
cd workshops/open-knowledge-format
PYTHONDONTWRITEBYTECODE=1 uv run python 01_foundations_and_spec_anatomy/01.1_why_okf_and_corpus_taxonomy/demo.py --dry-run
PYTHONDONTWRITEBYTECODE=1 uv run python 01_foundations_and_spec_anatomy/01.1_why_okf_and_corpus_taxonomy/solution.py --dry-run
```

## Official OKF v0.3 Documentation

| Topic | Official Documentation Link |
| :--- | :--- |
| OKF Overview | [Open Knowledge Format (`okf.md`)](https://okf.md/) |
| Specification & Non-Goals | [Canonical `SPEC.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) |
| Minimal Concept Quickstart | [OKF Quickstart (`okf.md/quickstart`)](https://okf.md/quickstart) |
| Positioning vs. `AGENTS.md` & `SKILL.md` | [OKF FAQ (`okf.md/faq`)](https://okf.md/faq) |
| Reference Acme Retail Bundle | [Upstream `bundles/acme_retail/index.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/index.md) |

## Next Lesson

Proceed to [Lesson 01.2 — Bundle Directory Layout & File Classification](../01.2_bundle_directory_layout_and_file_classification/README.md) to examine the six deterministic file classes and defend your bundle parser against symlink escapes and sibling-prefix traversal.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
