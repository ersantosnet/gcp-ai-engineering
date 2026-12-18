# Lesson 02.4 — Conflict Resolution & v0.2 to v0.3 Migration

Real enterprise knowledge bases rarely contain just one clean document per business term. Agents routinely retrieve overlapping definitions—a `stable`, `human-reviewed` metric alongside a `draft` proposal and a `deprecated`, stale legacy formula—while teams adopting Google Cloud Knowledge Catalog Context Sets currently bridge **OKF v0.2** workspaces (`catalog.yaml`, `_links.yaml`, boolean `verified: true`) with upstream **OKF v0.3** bundles. This lesson implements OKF v0.3's deterministic **4-level conflict resolution** (`resolve_conflict`) and executes lossless bidirectional **`v0.2` to `v0.3` migrations** across *both* generic OKF v0.2 bundles (`data/bundles/legacy_v02_bundle/`) and Knowledge Catalog Context Sets (`data/bundles/acme_retail_v02_context_set/`).

**Foundations Bridge:** [04 · Statistics for Evaluation](../../../../learning/00-math-for-ai/04_statistics_for_evaluation.ipynb) introduces structured ranking, precedence ordering, and rigorous verification methodology for comparing competing system outputs.

**Cross-Workshop Context (Read-Only):** See [Workshop #13 Lesson 02.4 — Context Sets, OKF v0.2 & Knowledge Studio](../../../knowledge-catalog-conversational-ai/02_business_glossaries_relationships_and_context_sets/02.4_context_sets_okf_v02_and_knowledge_studio/README.md) for the Knowledge Catalog Context Set authoring workflow (`@google-cloud/kcmd`, `curate-context`, and Knowledge Studio) whose `OKF v0.2` layout we migrate losslessly here.

## 🧠 Intuition First

Suppose an agent searches Acme Retail for "gross margin" and "margin policy" and pulls back four documents simultaneously:

1. `metrics/gross-margin.md` — `stable`, `human-reviewed`, fresh (`stale_after: 2027-12-31`).
2. `policies/margin-standard.md` — `stable`, `team:finance-ops` (`machine-confirmed`), fresh.
3. `policies/revenue-recognition.md` — `draft`, `unverified`, fresh.
4. `metrics/gross-margin-legacy.md` — `deprecated`, historical `I204` (`unverified`), stale (`2025-01-01`).

If an LLM resolves those four paragraphs by gut feel or vector similarity alone, a chatty deprecated paragraph can easily drown out the certified finance policy! OKF v0.3 replaces guesswork with a **total lexicographic precedence order** computed purely from frontmatter:

$$\text{rank}(d) = \bigl(\text{status}(d), \text{trust}(d), \mathbb{I}[\neg\text{stale}(d)], \text{generated}(d)\bigr)$$

Because `status` dominates `trust_tier`, which dominates `freshness`, which dominates `generated.at`, two conforming agents in different languages will always rank the same candidate set in the exact same order.

```mermaid
flowchart TB
    subgraph CONFLICT["Part 1: 4-Level OKF v0.3 Conflict Precedence"]
        C1["Level 1: status (stable=3 > draft=2 > deprecated=1 > unknown=0)"]
        C2["Level 2: trust_tier (human-reviewed=3 > machine-confirmed=2 > unverified=1)"]
        C3["Level 3: Freshness (not stale=1 > stale=0)"]
        C4["Level 4: Authorship Recency (newest generated.at descending)"]
        C1 --> C2 --> C3 --> C4
    end

    subgraph MIGRATE["Part 2: Lossless OKF v0.2 <-> v0.3 Migration"]
        L02["legacy_v02_bundle/ (okf_version: 0.2, provenance, verified: true, related_paths)"]
        CS02["acme_retail_v02_context_set/ (read-only catalog.yaml, _links.yaml, assets/)"]
        MIG["okf_lab.migration.migrate_v02_to_v03"]
        V03["Validated OKF v0.3 Bundle (generated, sources, verified[], x-kc-*, file-relative links)"]
        EXP["okf_lab.migration.export_v03_to_v02_context_set (Omits Tool-Managed catalog.yaml)"]
        L02 & CS02 --> MIG --> V03 --> EXP
    end
```

## The Four-Level Conflict Resolution Ladder (`okf_lab.trust.resolve_conflict`)

`resolve_conflict(docs, *, as_of=None)` sorts any sequence of `OkfDocument` objects from highest authority to lowest:

| Precedence Level | Field / Derived Signal | Descending Order | Example Tie-Break |
| :---: | :--- | :--- | :--- |
| **1** | `effective_status()` | `stable` (`3`) > `draft` (`2`) > `deprecated` (`1`) > `unknown` (`0`) | A `stable` `machine-confirmed` policy beats a `draft` `human-reviewed` proposal |
| **2** | `derive_trust_tier()` | `human-reviewed` (`3`) > `machine-confirmed` (`2`) > `unverified` (`1`) | Among `stable` docs, `human:finance-controller` beats `team:finance-ops` |
| **3** | `is_stale(..., as_of=now)` | `fresh` (`not stale`) > `stale` | Among two `stable` `human-reviewed` docs, the non-stale concept wins |
| **4** | `generated.at` | Newest RFC 3339 timestamp descending (missing sorts last) | Among equally fresh `stable` `human-reviewed` docs, the newer revision wins |

Deterministic tie-breaking on `concept_id` guarantees repeatable test assertions even when two documents share identical metadata across all four levels.

## Lossless Bidirectional Migration (`OKF v0.2` <-> `OKF v0.3`)

Organizations rarely upgrade every repository and catalog integration in a single weekend. `okf_lab/migration.py` automatically detects three bundle layouts via `detect_bundle_layout()`:

1. **`legacy_v02`** ([`data/bundles/legacy_v02_bundle/`](../../data/bundles/legacy_v02_bundle/index.md)): Generic OKF v0.2 bundle independent of Context Sets (`okf_version: "0.2"`, v0.2 `provenance`, boolean `verified: true` + `attestation`, bundle-root `related_paths`, and custom `x-legacy-owner`).
2. **`context_set_v02`** ([`data/bundles/acme_retail_v02_context_set/`](../../data/bundles/acme_retail_v02_context_set/agents.md)): Google Cloud Knowledge Catalog Preview Context Set (`catalog.yaml` with `type: context-set`, `_links.yaml`, `agents.md`, `assets/`, `documents/concepts/`, `learnings/`).
3. **`okf_v03`** ([`data/bundles/acme_retail_v03/`](../../data/bundles/acme_retail_v03/index.md)): Native OKF v0.3 bundle.

### Exact Field & Path Transformations (`migrate_v02_to_v03`)

| OKF v0.2 Construct | OKF v0.3 Migrated Construct | Lossless / Security Guarantee |
| :--- | :--- | :--- |
| `provenance: { generated_by, generated_at, source }` | `generated: { by, at }` + `sources: [{ resource }]` + `x-okf-v02-provenance` | Original block preserved under `x-` extension |
| `verified: true` + `attestation: finance-ops` | `verified: [{ by: "team:finance-ops", at: <date> }]` | Never fabricates `human:` from a boolean flag; stays `machine-confirmed` |
| Bundle-root path `tables/orders.md` (inside `metrics/`) | File-relative `../tables/orders.md` (`x-okf-related-paths` / body links) | Works natively in GitHub, VS Code, and v0.3 validators |
| Tool-managed `catalog.yaml` (`id: okf-retail-context-set`) | Read strictly **read-only**; stored in root `index.md` as `x-kc-context-set-id` & `x-kc-managed-by` | Source directory is never modified (`source_dir != target_dir`) |
| `_links.yaml` graph edges | File-relative `## Related Context Links` section + `x-kc-links` frontmatter | Enables round-trip export back to `_links.yaml` |
| Unknown / `x-*` keys (`x-legacy-owner`, `x-kc-document-type`) | Preserved verbatim + `x-okf-migrated-from: "0.2"` | Zero metadata loss; reported in `MigrationReport.preserved_extension_keys` |

When projecting an OKF v0.3 bundle back to Preview Context Set layout, `export_v03_to_v02_context_set()` generates `agents.md`, `assets/`, `documents/concepts/`, and `_links.yaml` (preserving full v0.3 `verified[]` in `x-okf-v03-verified`) while **intentionally omitting tool-managed `catalog.yaml`** so `@google-cloud/kcmd init`/`push` remains the sole owner of `catalog.yaml`.

### Side-by-Side Frontmatter Diff (`legacy_v02_bundle` -> OKF v0.3)

Compare `data/bundles/legacy_v02_bundle/metrics/gross-margin.md` before and after `migrate_v02_to_v03()`:

```yaml
# BEFORE (OKF v0.2)
provenance:
  generated_by: okf-enricher/0.2
  generated_at: "2026-08-15T12:00:00Z"
  source: https://bigquery.googleapis.com/v2/projects/acme-retail/datasets/okf_workshop/tables/orders
verified: true
attestation: finance-ops
x-legacy-owner: retail-bi
related_paths:
  - tables/orders.md

# AFTER (OKF v0.3 — zero data lost, strict validation passes)
generated:
  by: okf-enricher/0.2
  at: "2026-08-15T12:00:00Z"
sources:
  - resource: https://bigquery.googleapis.com/v2/projects/acme-retail/datasets/okf_workshop/tables/orders
verified:
  - by: team:finance-ops
    at: "2026-08-15T12:00:00Z"
x-legacy-owner: retail-bi
x-okf-related-paths:
  - ../tables/orders.md
x-okf-migrated-from: "0.2"
```

## Code Walkthrough (`okf_lab.trust` & `okf_lab.migration`)

```python
import datetime
import tempfile
from pathlib import Path
from okf_lab.migration import detect_bundle_layout, export_v03_to_v02_context_set, migrate_v02_to_v03
from okf_lab.parser import parse_okf_file
from okf_lab.scanner import scan_bundle
from okf_lab.trust import resolve_conflict
from okf_lab.validator import validate_bundle

bundles = Path("data/bundles")
as_of = datetime.datetime(2026, 12, 11, tzinfo=datetime.UTC)

# 1. Rank competing concepts by 4-level OKF conflict precedence
v03 = bundles / "acme_retail_v03"
docs = [parse_okf_file(v03, v03 / e.rel_path) for e in scan_bundle(v03)]
ranked = resolve_conflict(docs, as_of=as_of)
assert ranked[0].concept_id != "metrics/gross-margin-legacy"
assert ranked[-1].concept_id == "metrics/gross-margin-legacy"

# 2. Migrate BOTH legacy_v02_bundle AND acme_retail_v02_context_set into validated v0.3
assert detect_bundle_layout(bundles / "legacy_v02_bundle") == "legacy_v02"
assert detect_bundle_layout(bundles / "acme_retail_v02_context_set") == "context_set_v02"

with tempfile.TemporaryDirectory() as tmp:
    out_legacy = Path(tmp) / "legacy_out"
    rep_legacy = migrate_v02_to_v03(bundles / "legacy_v02_bundle", out_legacy, dry_run=False)
    assert validate_bundle(out_legacy, strict=True).ok
    assert "x-legacy-owner" in rep_legacy.preserved_extension_keys

    out_cs = Path(tmp) / "context_set_out"
    rep_cs = migrate_v02_to_v03(bundles / "acme_retail_v02_context_set", out_cs, dry_run=False)
    assert validate_bundle(out_cs, strict=True).ok
    assert "x-kc-links" in rep_cs.preserved_extension_keys
```

## 💥 Break-It Lab: Three Conflict & Migration Guardrails

Run `demo.py` to test three production failure scenarios:

1. **In-Place Source Mutation Refusal:** Calling `migrate_v02_to_v03(src, src, dry_run=False)` raises `ValueError` so tool-managed v0.2 Context Sets (`catalog.yaml`) can never be clobbered in place.
2. **Trust Downgrade Transparency (`I204`):** Migrating a v0.2 document whose `verified_at` predates `generated_at` automatically flags the concept inside `MigrationReport.trust_downgrades` rather than silently hiding lost verification freshness.
3. **No Forged `catalog.yaml` on Reverse Export:** Confirming `export_v03_to_v02_context_set()` writes `agents.md`, `assets/`, `documents/concepts/`, and `_links.yaml` while leaving `catalog.yaml` absent for `@google-cloud/kcmd` to initialize cleanly.

## Lesson Files & Hands-On Commands

| File | Role |
| :--- | :--- |
| [`demo.py`](./demo.py) | Runs 4-level conflict resolution across `acme_retail_v03`, migrates both `legacy_v02_bundle/` and `acme_retail_v02_context_set/` into validated OKF v0.3 bundles in a temp dir, tests inverse export, and runs the in-place/downgrade Break-It checks. |
| [`demo.ipynb`](./demo.ipynb) | Five-badge portable notebook interactively ranking conflicting concepts and inspecting lossless v0.2 <-> v0.3 migrations. |
| [`exercise.py`](./exercise.py) | Learner starter stubs for `rank_competing_concepts`, `migrate_and_verify_bundle`, and `verify_context_set_roundtrip`. |
| [`solution.py`](./solution.py) | Complete reference solution passing all offline assertions (`--dry-run` default). |

```bash
cd workshops/open-knowledge-format
PYTHONDONTWRITEBYTECODE=1 uv run python 02_provenance_trust_freshness_and_lifecycle/02.4_conflict_resolution_and_v02_to_v03_migration/demo.py --dry-run
PYTHONDONTWRITEBYTECODE=1 uv run python 02_provenance_trust_freshness_and_lifecycle/02.4_conflict_resolution_and_v02_to_v03_migration/solution.py --dry-run
```

## Official OKF v0.3 & Knowledge Catalog Documentation

| Topic | Official Documentation Link |
| :--- | :--- |
| Conflict Precedence & Spec Rules | [Canonical `SPEC.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) |
| Official v0.2 -> v0.3 Migration Guide | [Upstream `skills/okf-generate/references/migration.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-generate/references/migration.md) |
| Consumer Trust & Ranking Guide | [Upstream `skills/okf-consume/references/trust.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-consume/references/trust.md) |
| Knowledge Catalog Context Sets (OKF v0.2) | [Google Cloud Context Sets](https://docs.cloud.google.com/knowledge-catalog/docs/context-sets) |
| Managing Context Sets (`@google-cloud/kcmd`) | [Manage Context Sets](https://docs.cloud.google.com/knowledge-catalog/docs/manage-context-sets) |

## End of Module 02

You now command all four metadata governance properties of OKF v0.3—objective provenance, derived actor trust tiers, fail-non-fresh staleness with cycle-safe lifecycle forwarding, and deterministic 4-level conflict resolution—plus a lossless bidirectional bridge to OKF v0.2 Context Sets. Return to the [Module 02 Overview](../README.md), review the [Workshop Overview](../../README.md), or read ahead in [Lecture 03 — Validation, Scanning & Reference Bundles](../../lectures/03_validation_scanning_and_reference_bundles.md).

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
