# 03.2 — Progressive Disclosure & Bundle Scanning

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [Context Engineering](../../../../learning/12-prompt-and-context-engineering/04_context_engineering.ipynb) · **Module Hub:** [Module 03 — Validation, Scanning & Reference Bundles](../README.md) · **Lecture:** [Lecture 03](../../lectures/03_validation_scanning_and_reference_bundles.md)

Stuffing an entire knowledge repository into a system prompt wastes prompt tokens, degrades needle-in-a-haystack recall, and leaks deprecated or unverified drafts right alongside certified production metrics. Conversely, running vector embeddings over stable "known knowns" (schema definitions, accounting rules, KPI contracts) introduces index staleness, retrieval jitter, and extra round-trip latency.

This lesson implements **progressive disclosure** over OKF v0.3 `index.md` hierarchies (`0` embedding latency), exercises all **`7` filter flags** in `okf_lab.scanner.scan_bundle()`, packs prompt windows greedily via `pack_context_budget()`, and previews deterministic `index.md` regeneration with `regenerate_indexes()`.

## 🧠 Intuition First

Think of progressive disclosure like navigating a well-organized engineering handbook rather than feeding every page through a shredder and guessing which scraps match:

1. **Level 0 — Root `index.md`:** A 1 KB directory map listing top-level sections (`tables/`, `metrics/`, `computations/`, `policies/`, `skills/`, `attesters/`) with one-sentence summaries. The agent pays near-zero tokens to orient itself.
2. **Level 1 — Subdirectory `index.md` or 7-Flag `scanner.py`:** Instead of opening every file, the agent filters deterministically by `--type`, `--tag`, `--grep`, `--current`, `--stale`, `--deprecated`, or `--unverified`. Deprecated legacy definitions (`metrics/gross-margin-legacy.md`) drop out immediately under `--current`.
3. **Level 2 — Greedy `pack_context_budget()`:** When multiple concepts match, `pack_context_budget()` always pins root `index.md` first and then admits candidate concepts in strict **OKF conflict precedence** (`status` -> `trust_tier` -> freshness -> `generated.at`) and shallowest directory hop depth until the soft character ceiling is met.

Sorting $k$ matching concepts across a bundle of $n$ total bytes runs in deterministic near-linear time without any model inference:

$$T_{\text{pack}}(k, n) = \mathcal{O}(k \log k + n)$$

```python
# Compare naive full-bundle prompt stuffing vs. targeted --current --tag margin scan
full_bundle_chars = 18_500
targeted_pack_chars = 3_950
token_savings_pct = (1.0 - targeted_pack_chars / full_bundle_chars) * 100.0  # ~78.6% saved
```

Skipping irrelevant concepts cuts prompt size dramatically while guaranteeing that `human-reviewed`, `stable`, fresh concepts always occupy the front of the context window.

## Progressive Disclosure & Budget Packing Flow

```mermaid
flowchart LR
    ROOT["Level 0: Root index.md (Always Preserved)"] --> SCAN["Level 1: okf_lab.scanner.scan_bundle (7 Deterministic Flags)"]
    SCAN --> RANK["Rank by 4-Level Conflict Precedence + Shallowest Hop Depth"]
    RANK --> PACK["Level 2: Greedy pack_context_budget (used_chars <= budget)"]
    PACK --> INC["Included Concepts -> Prompt Context Window"]
    PACK --> SKIP["Skipped Concepts -> Explicit Truncation Audit List"]
```

### All `7` Canonical `scanner.py` Filter Flags

| CLI Flag | Python Kwarg (`scan_bundle`) | Deterministic Filter Semantics | Example on `acme_retail_v03` |
| :--- | :--- | :--- | :--- |
| `--type` | `concept_type` | Case-insensitive exact match on frontmatter `type` | `--type "Attested Computation"` -> `2` concepts (`gross-margin-period`, `revenue-ytd`) |
| `--tag` | `tag` | Case-insensitive exact membership in `tags[]` | `--tag cogs` -> `gross-margin`, `gross-margin-period` |
| `--grep` | `grep` | Case-insensitive substring across ID, title, description, tags, and body | `--grep "LEFT JOIN"` -> COGS metric, computation, and policy |
| `--current` | `current_only=True` | Keeps only `status in {"stable", "draft"}` (excludes `deprecated` and `unknown`) | Excludes `metrics/gross-margin-legacy` automatically |
| `--stale` | `stale_only=True` | Keeps concepts where `now >= stale_after` (or malformed `stale_after`) | Surfaces `metrics/gross-margin-legacy` (`stale_after: 2025-01-01`) |
| `--deprecated` | `deprecated_only=True` | Keeps only `status == "deprecated"` | Returns `metrics/gross-margin-legacy` for cleanup audits |
| `--unverified` | `unverified_only=True` | Keeps concepts whose derived trust tier is `"unverified"` | Surfaces `policies/revenue-recognition` (`draft`) and historical-only `gross-margin-legacy` |

### Root vs. Subdirectory `index.md` Rules During Regeneration

`regenerate_indexes(bundle_root, dry_run=True)` previews regenerated navigation files without writing to disk unless `dry_run=False`:

1. **Root `index.md`:** Preserves existing bundle-root YAML frontmatter (defaulting `okf_version: "0.3"`, `title`, and `description`) and links every top-level section.
2. **Subdirectory `index.md` (`tables/index.md`, `metrics/index.md`, ...):** Strictly **frontmatter-free** per OKF v0.3 (`E201` if frontmatter appears), linking child subdirectories and sibling concept files using file-relative paths.

## Hands-On Walkthrough

Run [`demo.py`](./demo.py) to exercise every filter flag against `data/bundles/acme_retail_v03/`, compare `pack_context_budget()` across `2500`, `4500`, and `10000` character budgets, and preview `regenerate_indexes(dry_run=True)`.

### Expected `--dry-run` Output Shape

```json
{
  "lesson": "03.2_progressive_disclosure_and_bundle_scanning",
  "total_concepts": 9,
  "flag_counts": {
    "type_attested_computation": 2,
    "tag_margin": 4,
    "grep_left_join": 3,
    "current_only": 8,
    "stale_only": 1,
    "deprecated_only": 1,
    "unverified_only": 2
  },
  "budget_comparison": {
    "2500": {"included_count": 2, "root_index_preserved": true},
    "4500": {"included_count": 3, "root_index_preserved": true}
  },
  "regenerated_index_count": 7
}
```

### Commands

```bash
cd workshops/open-knowledge-format

# 1. Run the Lesson 03.2 demo (offline --dry-run default)
uv run python 03_validation_scanning_and_reference_bundles/03.2_progressive_disclosure_and_bundle_scanning/demo.py --dry-run

# 2. Run the standalone scanner CLI with filters and soft context budget
uv run python -m okf_lab.scanner data/bundles/acme_retail_v03 --tag margin --current --budget 4500 --json

# 3. Run the reference solution
uv run python 03_validation_scanning_and_reference_bundles/03.2_progressive_disclosure_and_bundle_scanning/solution.py --dry-run
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive five-runtime walkthrough.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `scan_certified_margin_context(bundle_root, *, budget_chars=4500, as_of=None)` — filter `bundle_root` with `tag="margin"` and `current_only=True`, then pack within `budget_chars` using `pack_context_budget()`.
2. `audit_steward_attention_queue(bundle_root, *, as_of=None)` — combine `--stale`, `--deprecated`, and `--unverified` scans to return an actionable steward maintenance queue.
3. `preview_clean_index_regeneration(bundle_root)` — invoke `regenerate_indexes(bundle_root, dry_run=True)` and verify that root `index.md` starts with `---` (`okf_version: "0.3"`) while every subdirectory `index.md` contains zero YAML frontmatter.

Compare your implementation against [`solution.py`](./solution.py).

## 💥 Break-It & Context Packing Traps

| Failure Mode | Trigger in Lab | Observed Outcome | Production Mitigation |
| :--- | :--- | :--- | :--- |
| **Omitting `--current` in agent retrieval** | Scan `tag="margin"` without `current_only=True` | `metrics/gross-margin-legacy` (`deprecated`, `stale`) enters candidate list | Always pass `current_only=True` for consumer retrieval; reserve unfiltered scans for steward audits |
| **Zero or negative budget** | `pack_context_budget(..., context_budget=0)` | Raises `ValueError` fail-closed | Enforce positive `context_budget` floors at tool boundaries |
| **Tiny budget crowding out concepts** | Set `context_budget=1500` when root `index.md` is ~1.3 KB | Root `index.md` stays pinned while concept bodies move to `skipped[]` | Inspect `skipped[]` explicitly and raise budget or narrow `--type`/`--tag` filters |
| **Historical verification confusion** | Inspect `gross-margin-legacy` with `--unverified` | Included as `unverified` because `2024-06-15 < 2026-09-01` (`I204`) | Re-verify after substantive edits so current `verified[]` timestamps restore trust |
| **Frontmatter in regenerated subdir index** | Custom script emits `---` into `metrics/index.md` | `validate_bundle()` fails with `E201` | Always use `regenerate_indexes()` and assert `not text.startswith("---")` on subdirs |

## Key Takeaways

- Progressive disclosure (`index.md` -> 7-flag `scanner.py` -> greedy `pack_context_budget()`) delivers zero-latency, auditable retrieval for static enterprise knowledge.
- Always pass `--current` in production agent loops so deprecated or unrecognized-status concepts never contaminate answers.
- `pack_context_budget()` always pins root `index.md` first and surfaces every omitted concept in `skipped[]` so truncation is never silent.

## Progressive Disclosure Engineering Checklist

1. **Pin Level-0 Navigation First:** Keep root `index.md` concise (under `2,000` characters) with one-sentence summaries per subdirectory so every consumer retains global orientation inside tight context windows.
2. **Combine Narrow Filters Before Packing:** Pair `--current` with `--type` or `--tag` before invoking `pack_context_budget()` so high-priority `human-reviewed` concepts are never crowded out by unrelated domains.
3. **Audit `skipped[]` on Every Run:** Treat a non-empty `skipped[]` array as a signal to either refine your filter query or split an overly broad concept file into smaller, focused Markdown documents.
4. **Keep Subdirectory Indexes Pure Markdown:** Run `regenerate_indexes(bundle_root, dry_run=True)` in CI to detect stale navigation links while verifying that zero subdirectory `index.md` files accidentally gain YAML frontmatter (`E201`).
5. **Run Periodic Steward Triage:** Schedule weekly `--stale`, `--deprecated`, and `--unverified` scans (`audit_steward_attention_queue()`) so aging definitions are re-verified or formally superseded before users notice drift.

## Self-Check Review Questions

1. **Why does `metrics/gross-margin-legacy` appear under BOTH `--deprecated`, `--stale`, and `--unverified`?**
   <details><summary>Answer</summary>Its frontmatter sets `status: deprecated` and `stale_after: "2025-01-01"` (past the reference date), and its only `verified[]` entry (`2024-06-15`) predates `generated.at` (`2026-09-01`), making it historical (`I204`) with zero current verifications.</details>
2. **How does `pack_context_budget()` break ties between two `stable`, `human-reviewed`, fresh concepts?**
   <details><summary>Answer</summary>After 4-level OKF conflict precedence (`status`, `trust_tier`, freshness, newest `generated.at`), it prefers shallower directory depth (`rel_path.count("/")`) and then deterministic lexical `concept_id` order.</details>

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| OKF Quickstart & Navigation | [OKF Quickstart (`okf.md/quickstart`)](https://okf.md/quickstart) |
| OKF v0.3 Specification | [OKF v0.3 Specification (`SPEC.md`)](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) |
| Upstream Index Synthesis | [`src/reference_agent/bundle/index.py`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/src/reference_agent/bundle/index.py) |
| Upstream Consume Skill | [`skills/okf-consume/SKILL.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-consume/SKILL.md) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
