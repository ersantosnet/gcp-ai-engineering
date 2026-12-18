# Lesson 02.2 — Actor Schemes & Trust Tier Derivation

Knowing *who* generated a document (`generated.by`) is only half the story; an AI agent also needs to know whether someone independently checked it (`verified[]`) **after** the last substantive change. OKF v0.3 introduces a strict `<scheme>:<id>` actor grammar (`human:`, `team:`, `process:`, and `<producer>/<version>`), maps current verification events deterministically into three **trust tiers** (`human-reviewed`, `machine-confirmed`, `unverified`), enforces the **verification recency filter** (`verified[].at >= generated.at`, emitting `I204` on historical sign-offs), and protects human sign-offs against pointless linter churn via the **trivial-edit rule**.

**Foundations Bridge:** [03 · Probability and Information](../../../../learning/00-math-for-ai/03_probability_and_information.ipynb) develops formal reasoning over discrete evidence channels—explaining why deterministic provenance-backed tiers beat uncalibrated probability guesses.

## 🧠 Intuition First

Consider a common failure mode in enterprise documentation wikis:

1. In June 2024, `human:analytics-lead` signs off on `metrics/gross-margin-legacy.md`.
2. In September 2026, an automated enrichment job rewrites the document and updates `generated.at` to `2026-09-01T10:00:00Z`.
3. Under OKF v0.2, that two-year-old `verified: true` flag stayed green forever—tricking downstream agents into treating an unreviewed automated rewrite as human-approved!

OKF v0.3 closes that loophole with two paired rules:

- **Recency Filtering (`verified[].at >= generated.at`):** Any verification older than `generated.at` remains in YAML as permanent audit history (`I204`) but is **excluded** from the current trust tier.
- **Accountable Actor Schemes (`human:` vs. `team:`):** Only a named individual (`human:<id>`) elevates a concept to `human-reviewed`. Group umbrellas (`team:<id>`), CI pipelines (`process:<id>`), and producers (`<producer>/<version>`) yield **`machine-confirmed`**, never `human-reviewed`, so individual accountability cannot hide behind a team alias.

```mermaid
flowchart TB
    FM["Concept Frontmatter (generated.at + verified[])"] --> SPLIT["1. Partition verified[] Against generated.at"]
    SPLIT -->|"verified.at < generated.at"| HIST["Historical Verification (Kept for Audit; Validator Info I204)"]
    SPLIT -->|"verified.at >= generated.at (or no generated.at)"| CUR["Current Verification Events"]
    CUR -->|"Empty"| UNV["Trust Tier: unverified (Rank 1)"]
    CUR --> ACTOR["2. Classify Actor via ACTOR_SCHEME_RE"]
    ACTOR -->|"Any human:id Actor"| HUM["Trust Tier: human-reviewed (Rank 3)"]
    ACTOR -->|"Only team:, process:, or producer/version"| MAC["Trust Tier: machine-confirmed (Rank 2)"]
    ACTOR -->|"Only Invalid Bare Strings"| UNV
```

## The `<scheme>:<id>` Actor Grammar (`okf_lab.trust.classify_actor`)

Every actor identifier in `generated.by` and `verified[].by` is classified against `ACTOR_SCHEME_RE`:

| Actor Pattern | Example | `classify_actor()` | Derived Trust Tier When Current | Accountability Meaning |
| :--- | :--- | :---: | :---: | :--- |
| `` `human:<id>` `` | `human:analytics-lead` | `"human"` | **`human-reviewed`** (`3`) | Named individual taking explicit responsibility for verifying accuracy |
| `` `team:<id>` `` | `team:finance-ops` | `"team"` | **`machine-confirmed`** (`2`) | Organizational group label; lacks single-person audit sign-off |
| `` `process:<id>` `` | `process:ci-schema-gate` | `"process"` | **`machine-confirmed`** (`2`) | Deterministic automated pipeline or schema check |
| `` `<producer>/<version>` `` | `okf-enricher/0.3` | `"producer"` | **`machine-confirmed`** (`2`) | Automated software producer or enrichment agent with version tag |
| Bare or malformed string | `alice`, `finance_team` | `"invalid"` | Ignored (`unverified` if sole entry) | Missing scheme prevents unambiguous actor interpretation |

> [!IMPORTANT]
> **Why `team:finance-ops` Yields `machine-confirmed`, Never `human-reviewed`:** Look at `data/bundles/acme_retail_v03/policies/margin-standard.md`. Even though its `verified` entry (`team:finance-ops` on `2026-10-18T16:00:00Z`) is newer than `generated.at` (`2026-10-15T12:00:00Z`), `derive_trust_tier()` returns **`machine-confirmed`**. OKF v0.3 deliberately reserves `human-reviewed` for `human:` actors so compliance audits can always trace human review to an identifiable person.

## Verification Recency & Historical Sign-Offs (`I204`)

`partition_verifications(frontmatter)` splits `verified[]` into `(current, historical)` using strict RFC 3339 comparison:

$$\text{current}(v) \iff (\text{generated.at is absent}) \lor \bigl(\text{ts}(v.\text{at}) \ge \text{ts}(\text{generated.at})\bigr)$$

Inspect three real concepts inside `data/bundles/acme_retail_v03/`:

| Concept | `generated.at` | `verified[]` Entry | Partition | Derived Trust Tier |
| :--- | :--- | :--- | :--- | :--- |
| `tables/orders.md` | `2026-10-15T12:00:00Z` | `human:analytics-lead` (`2026-10-16T09:30:00Z`) | `1` current, `0` historical | **`human-reviewed`** |
| `policies/margin-standard.md` | `2026-10-15T12:00:00Z` | `team:finance-ops` (`2026-10-18T16:00:00Z`) | `1` current, `0` historical | **`machine-confirmed`** |
| `metrics/gross-margin-legacy.md` | `2026-09-01T10:00:00Z` | `human:analytics-lead` (`2024-06-15T14:00:00Z`) | `0` current, `1` historical (**`I204`**) | **`unverified`** |
| `policies/revenue-recognition.md` | `2026-11-20T09:00:00Z` | *(none)* | `0` current, `0` historical | **`unverified`** |

Notice how `metrics/gross-margin-legacy.md` still retains `human:analytics-lead` in its YAML for historical traceability, while `derive_trust_tier()` safely demotes it to `unverified` and `validate_bundle()` emits informational diagnostic **`I204`**.

## The Trivial-Edit Rule (`should_bump_generated_at`)

If bumping `generated.at` immediately demotes existing human verifications to historical (`I204`), an over-eager formatter or link-migration script could wipe out an entire organization's human approvals overnight!

OKF v0.3 prevents verification churn via the **trivial-edit rule**, implemented deterministically in `okf_lab.trust.should_bump_generated_at(old_doc, new_body, new_fm)`:

- **Return `False` (keep `generated.at` unchanged):**
  - Whitespace or line-ending normalization (`\r\n` -> `\n`, collapsing multiple spaces in prose).
  - Rewriting Markdown link destinations during directory moves or v0.2 -> v0.3 migration (e.g., changing `[Orders](tables/orders.md)` to `[Orders](../tables/orders.md)` while keeping link label text intact).
  - Appending a new `verified[]` entry (confirming a document does not alter its authored content!).
- **Return `True` (MUST bump `generated.at`):**
  - Editing formulas, SQL queries inside fenced code blocks, prose claims, table schemas, `status`, `stale_after`, `sources[]`, or `tags`.

### Multiple Verifiers & Append-Only Audit History

A concept can accumulate multiple entries inside `verified[]` over its lifetime—for example, a nightly CI schema check (`process:ci-schema-gate`), a team review (`team:finance-ops`), and a quarterly controller sign-off (`human:finance-controller`):

```yaml
generated:
  by: okf-enricher/0.3
  at: "2026-10-15T12:00:00Z"
verified:
  - by: human:analytics-lead        # Historical (< generated.at -> emits I204, kept for audit)
    at: "2025-12-01T10:00:00Z"
  - by: team:finance-ops            # Current (>= generated.at -> machine-confirmed)
    at: "2026-10-16T08:00:00Z"
  - by: human:finance-controller    # Current (>= generated.at -> elevates to human-reviewed!)
    at: "2026-10-18T11:30:00Z"
```

`derive_trust_tier()` takes the **highest** trust tier among all *current* verifications (`human-reviewed` > `machine-confirmed` > `unverified`). Because `human:finance-controller` is current, the concept derives `"human-reviewed"` even while keeping the 2025 historical verification intact for compliance traceability. Never delete historical `verified[]` entries during updates; let `partition_verifications()` filter them automatically.

## Code Walkthrough (`okf_lab.trust`)

```python
from pathlib import Path
from okf_lab.parser import parse_okf_file
from okf_lab.trust import (
    classify_actor,
    derive_trust_tier,
    partition_verifications,
    should_bump_generated_at,
)

bundle = Path("data/bundles/acme_retail_v03")
policy = parse_okf_file(bundle, bundle / "policies" / "margin-standard.md")
legacy = parse_okf_file(bundle, bundle / "metrics" / "gross-margin-legacy.md")

assert classify_actor("team:finance-ops") == "team"
assert derive_trust_tier(policy.frontmatter) == "machine-confirmed"

cur, hist = partition_verifications(legacy.frontmatter)
assert len(cur) == 0 and len(hist) == 1
assert derive_trust_tier(legacy.frontmatter) == "unverified"

# Trivial link rewrite keeps generated.at unchanged; substantive formula edit requires bump
orders = parse_okf_file(bundle, bundle / "tables" / "orders.md")
trivial_body = orders.body.replace("../metrics/revenue.md", "/metrics/revenue.md")
substantive_body = orders.body.replace("COMPLETED", "PENDING")
assert should_bump_generated_at(orders, trivial_body, orders.frontmatter) is False
assert should_bump_generated_at(orders, substantive_body, orders.frontmatter) is True
```

## 💥 Break-It Lab: Three Trust-Escalation & Churn Traps

Run `demo.py` to test three real trust edge cases:

1. **Team-Alias Escalation Trap:** Confirming that `verified: [{ by: "team:finance-ops", at: "2026-10-18T16:00:00Z" }]` stays `machine-confirmed` and never escalates to `human-reviewed` unless an explicit `human:<id>` entry is present.
2. **Invalid Bare Actor & Malformed `verified` Entry (`E211`):** Confirming that `by: "alice"` (no scheme) yields `classify_actor("alice") == "invalid"` and cannot elevate trust, while a `verified[]` entry missing `at` fails validation with error `E211`.
3. **Substantive Edit Without Bumping `generated.at`:** Demonstrating how `should_bump_generated_at()` detects a subtle formula change (`gross_amount - discount_amount` -> `gross_amount`) so CI or authoring tools force a `generated.at` bump and trigger re-verification (`I204`).

## Lesson Files & Hands-On Commands

| File | Role |
| :--- | :--- |
| [`demo.py`](./demo.py) | Audits actor classifications, current vs. historical verifications (`I204`), and derived trust tiers across `acme_retail_v03`, then runs the trivial-edit and `E211` Break-It checks offline. |
| [`demo.ipynb`](./demo.ipynb) | Five-badge portable notebook interactively testing `classify_actor()`, `partition_verifications()`, `derive_trust_tier()`, and `should_bump_generated_at()`. |
| [`exercise.py`](./exercise.py) | Learner starter stubs for `audit_bundle_trust_tiers`, `evaluate_edit_impact`, and `classify_actor_samples`. |
| [`solution.py`](./solution.py) | Complete reference solution exercising `okf_lab.trust` offline (`--dry-run` default). |

```bash
cd workshops/open-knowledge-format
PYTHONDONTWRITEBYTECODE=1 uv run python 02_provenance_trust_freshness_and_lifecycle/02.2_actor_schemes_and_trust_tier_derivation/demo.py --dry-run
PYTHONDONTWRITEBYTECODE=1 uv run python 02_provenance_trust_freshness_and_lifecycle/02.2_actor_schemes_and_trust_tier_derivation/solution.py --dry-run
```

## Official OKF v0.3 Documentation

| Topic | Official Documentation Link |
| :--- | :--- |
| Actor Schemes & Trust Tiers | [Canonical `SPEC.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) |
| Consumer Trust Reference | [Upstream `skills/okf-consume/references/trust.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-consume/references/trust.md) |
| Spec Overview (`okf.md/spec`) | [OKF Specification (`okf.md/spec`)](https://okf.md/spec) |
| Upstream `margin-standard.md` | [Upstream `bundles/acme_retail/policies/margin-standard.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/policies/margin-standard.md) |

## Next Lesson

Continue to [Lesson 02.3 — Freshness, Staleness & Lifecycle Forwarding](../02.3_freshness_staleness_and_lifecycle_forwarding/README.md) to evaluate absolute RFC 3339 `stale_after` checks, lifecycle statuses, cycle-safe `superseded_by` chains, and non-standard frontmatter keys.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
