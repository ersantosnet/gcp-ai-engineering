# Lesson 02.1 — Provenance, Credibility Signals & Footnotes

When an AI agent states that Acme Retail gross margin requires deducting four separate Cost of Goods Sold (COGS) components, an auditor immediately asks two questions: *Where did that fact come from?* and *How recently was that upstream source active?* Plain Markdown wikis rarely capture either answer in a machine-checkable form, while naive AI pipelines invent opaque, uncalibrated `confidence: 0.94` scores that cannot be audited. OKF v0.3 replaces subjective scores with structured **`generated`** metadata, **`sources[]`** provenance entries, **objective credibility signals** (`author`, `usage_count` + sibling `usage_window`, `last_modified`), and claim-level CommonMark **`[^id]` footnotes**.

**Foundations Bridge:** [06 · From EDA to Data Contracts](../../../../learning/01-exploratory-data-analysis/06_from_eda_to_data_contracts.ipynb) connects exploratory observations to formal, auditable metadata contracts so downstream consumers never rely on undocumented assumptions.

## 🧠 Intuition First

Suppose an enrichment agent crawls two internal sources to document the `orders` table:

- **Source A:** The live BigQuery `okf_workshop.orders` DDL backed by `14,820` production queries over the last 90 days (`2026-07-01` to `2026-10-01`), modified `2026-10-10T18:00:00Z`, authored by `team:data-platform`.
- **Source B:** An archived 2024 wiki page with `0` recent queries, last modified `2024-06-01`.

If an LLM reduces both to subjective floats (`0.91` vs. `0.83`), no policy engine can verify how those numbers were computed, compare them across models, or alert when Source A changes upstream. By contrast, recording **objective credibility signals** lets every consumer apply transparent, reproducible rules—such as preferring sources with recent `last_modified` timestamps and non-trivial `usage_count` over a declared `usage_window`—while footnotes (`[^1]`, `[^cogs-audit]`) link individual prose sentences straight to their backing source entries.

```mermaid
flowchart LR
    UP1["Upstream Source 1: BigQuery DDL + 90-Day Audit Logs"] --> SRC["Frontmatter sources[] (resource REQUIRED, id, author, usage_count, last_modified)"]
    WIN["Top-Level usage_window (from, to RFC 3339)"] --> SRC
    GEN["Frontmatter generated (by REQUIRED, at RFC 3339)"] --> DOC["OKF v0.3 Concept Document"]
    SRC --> DOC
    DOC --> BODY["Prose Body With Claim-Level Footnotes [^id]"]
    BODY --> AUDIT["Auditable Consumer Verification (Zero Subjective Confidence Scores)"]
```

## Separating Authorship (`generated`) from Evidence (`sources[]`)

OKF v0.3 cleanly decouples **who created or edited the Markdown file** from **what upstream evidence supports the claims inside it**:

| Frontmatter Block | Required Sub-Key | Optional Sub-Keys | Validator Error When Malformed |
| :--- | :--- | :--- | :--- |
| **`generated`** | `by` (non-empty actor string) | `at` (strict RFC 3339 timestamp), `x-*` | **`E210`** (missing/empty `by`) or **`E212`** (invalid `at`) |
| **`sources[]`** | `resource` (URI, table FQN, or path) | `id`, `title`, `author`, `usage_count`, `last_modified`, `x-*` | **`E213`** (missing/empty `resource`) or **`E212`** (invalid `last_modified`) |
| **`usage_window`** | *(optional top-level sibling)* | `from`, `to` (both strict RFC 3339 timestamps) | **`E212`** (invalid `from` or `to`) |

Notice a subtle schema detail in `SPEC.md`: **`usage_window` (`from` / `to`) is a sibling of `sources[]` at the document frontmatter level** (or paired per source window where declared), giving `usage_count` an explicit time denominator! Saying `usage_count: 14820` without stating whether that occurred over 1 day, 90 days, or 5 years is meaningless; pairing `usage_count: 14820` with `usage_window: { from: "2026-07-01", to: "2026-10-01" }` yields a concrete order-of-magnitude adoption rate (`~161` queries/day).

## Objective Credibility Signals vs. Subjective Confidence Scores

OKF v0.3 deliberately omits any `confidence` or `trust_score` float in its core schema:

1. **`author`:** Identifies who owns the upstream source (`team:data-platform`, `human:finance-controller`, `okf-enricher/0.3`), letting consumers distinguish authoritative system owners from informal drafts.
2. **`usage_count` + `usage_window`:** Measures real operational reliance (query executions, dashboard reads, API calls) over a bounded RFC 3339 window.
3. **`last_modified`:** Records when the upstream source changed so consumers can detect **upstream drift** whenever `source.last_modified > generated.at` (the source changed *after* the OKF document was generated!).
4. **Claim-Level Footnotes (`[^id]`):** Links specific statements in the Markdown body directly to `sources[].id` entries—making it obvious which sentences come from Finance Ops workpapers (`[^cogs-audit]`) versus BigQuery audit logs (`[^1]`).

Inspect how `data/bundles/acme_retail_v03/tables/orders.md` combines all four signals:

```yaml
generated:
  by: okf-enricher/0.3
  at: "2026-10-15T12:00:00Z"
usage_window:
  from: "2026-07-01"
  to: "2026-10-01"
sources:
  - id: "1"
    resource: https://bigquery.googleapis.com/v2/projects/acme-retail/datasets/okf_workshop/tables/orders
    title: BigQuery orders table DDL and 90-day query audit logs
    author: team:data-platform
    usage_count: 14820
    last_modified: "2026-10-10T18:00:00Z"
```

And in the Markdown body:

```markdown
The `orders` table records one row per customer checkout transaction across web and mobile channels[^1].
...
[^1]: Sourced from BigQuery `okf_workshop.orders` DDL and 90-day usage telemetry (`14,820` queries between `2026-07-01` and `2026-10-01`).
```

## Quantifying Usage Rate & Upstream Drift

Two simple deterministic expressions turn frontmatter provenance into operational alerts:

$$\text{rate} = \frac{\text{usage}}{\max(1, (\text{to} - \text{from})_{\text{days}})}$$

```python
from okf_lab.parser import parse_rfc3339

window_days = max(1, (parse_rfc3339("2026-10-01") - parse_rfc3339("2026-07-01")).days)
daily_rate = 14820 / window_days  # ~161.1 queries/day
drifted = parse_rfc3339("2026-10-10T18:00:00Z") > parse_rfc3339("2026-10-15T12:00:00Z")  # False
```

When `drifted` flips to `True`, CI can flag the concept for re-enrichment before its `stale_after` deadline even arrives!

### Claim-Level Footnote Hygiene Checklist

Strong OKF bundles keep inline prose concise while anchoring every consequential claim (schema filters, COGS components, policy exemptions) to an explicit `sources[]` entry:

| Check | Conformant Pattern | Anti-Pattern to Flag in Review |
| :--- | :--- | :--- |
| **Source ID Matching** | Inline `[^cogs-audit]` matches both `[^cogs-audit]: ...` definition and `sources[].id: cogs-audit` | Inline `[^1]` with no matching `sources[]` entry |
| **Single vs. Multiple Sources** | One concept can cite both a BigQuery DDL source (`[^ddl]`) and a Finance handbook (`[^fin-handbook]`) | Merging distinct evidence channels into one vague URL |
| **Objective Signals Only** | `author`, `usage_count`, `usage_window`, `last_modified` | Inventing `confidence: 0.95` or `ai_certainty: high` |
| **Upstream Drift Gate** | Verify `source.last_modified <= generated.at` during CI | Ignoring newer upstream DDL modifications after doc generation |

Notice also that `okf_lab.parser.normalize_frontmatter()` wraps a single `sources` mapping into a 1-element list automatically, so consumers can always iterate `for src in doc.frontmatter.get("sources", []):` safely without special-casing dict vs. list shapes.

## Code Walkthrough (`okf_lab.parser` & `okf_lab.validator`)

```python
import re
from pathlib import Path
from okf_lab.parser import parse_okf_file, parse_rfc3339

bundle = Path("data/bundles/acme_retail_v03")
orders = parse_okf_file(bundle, bundle / "tables" / "orders.md")

gen_at = parse_rfc3339(orders.frontmatter["generated"]["at"])
source_ids = {str(s["id"]) for s in orders.frontmatter.get("sources", []) if "id" in s}
inline_refs = set(re.findall(r"\[\^([A-Za-z0-9_-]+)\](?!:)", orders.body))
footnote_defs = set(re.findall(r"(?m)^\[\^([A-Za-z0-9_-]+)\]:", orders.body))

assert inline_refs == footnote_defs == source_ids == {"1"}
print("Verified footnote-to-source alignment:", sorted(source_ids), "| generated_at:", gen_at.isoformat())
```

## 💥 Break-It Lab: Four Provenance Defects Caught Deterministically

Run `demo.py` to test four realistic provenance failures inside an isolated temporary bundle:

1. **Missing `sources[].resource` (`E213`):** Declaring a source with `title` and `author` but omitting `resource` fails validation with error `E213`.
2. **Missing `generated.by` (`E210`):** Declaring `generated: { at: "2026-10-15T12:00:00Z" }` without `by` fails validation with error `E210`.
3. **Malformed `last_modified` (`E212`):** Putting a naive timestamp `"2026-10-10T18:00:00"` (missing UTC offset) in `sources[0].last_modified` triggers `E212`.
4. **Dangling Footnote & Upstream Drift Detection:** Inserting an orphan footnote `[^missing-ref]` or setting `sources[0].last_modified` *newer* than `generated.at` is immediately flagged by the provenance auditor before consumers trust stale summaries.

## Lesson Files & Hands-On Commands

| File | Role |
| :--- | :--- |
| [`demo.py`](./demo.py) | Audits provenance, daily usage rates, upstream drift, and `[^id]` footnote alignment across `acme_retail_v03`, then triggers `E210`, `E212`, `E213`, and drift Break-It cases offline. |
| [`demo.ipynb`](./demo.ipynb) | Five-badge portable notebook inspecting `orders.md` and `gross-margin.md` provenance signals, computing usage-window rates, and validating footnote alignment. |
| [`exercise.py`](./exercise.py) | Learner starter stubs for `extract_provenance_signals`, `verify_footnote_source_alignment`, and `audit_bundle_provenance`. |
| [`solution.py`](./solution.py) | Complete reference solution passing all offline assertions (`--dry-run` default). |

```bash
cd workshops/open-knowledge-format
PYTHONDONTWRITEBYTECODE=1 uv run python 02_provenance_trust_freshness_and_lifecycle/02.1_provenance_credibility_signals_and_footnotes/demo.py --dry-run
PYTHONDONTWRITEBYTECODE=1 uv run python 02_provenance_trust_freshness_and_lifecycle/02.1_provenance_credibility_signals_and_footnotes/solution.py --dry-run
```

## Official OKF v0.3 Documentation

| Topic | Official Documentation Link |
| :--- | :--- |
| Provenance, `sources[]` & Footnotes | [Canonical `SPEC.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) |
| Frontmatter Provenance Schema | [Upstream `skills/okf-generate/references/frontmatter.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-generate/references/frontmatter.md) |
| Spec Overview (`okf.md/spec`) | [OKF Specification (`okf.md/spec`)](https://okf.md/spec) |
| Reference Acme Retail `orders.md` | [Upstream `bundles/acme_retail/tables/orders.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/tables/orders.md) |

## Next Lesson

Proceed to [Lesson 02.2 — Actor Schemes & Trust Tier Derivation](../02.2_actor_schemes_and_trust_tier_derivation/README.md) to enforce `<scheme>:<id>` actor validation, verify why `team:` yields `machine-confirmed`, apply the trivial-edit rule, and separate current vs. historical (`I204`) verifications.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
