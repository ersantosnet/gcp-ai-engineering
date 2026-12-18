# Lesson 02.3 — Freshness, Staleness & Lifecycle Forwarding

Even a human-reviewed concept decays over time: fiscal calendars turn over, accounting standards add cost lines, and legacy definitions get retired while old bookmarks continue pointing to them. OKF v0.3 models **freshness** (`stale_after`) and **lifecycle** (`status` + `superseded_by`) as orthogonal, machine-checkable properties. In this lesson you will evaluate absolute RFC 3339 `stale_after` checks (failing non-fresh on malformed values), normalize lifecycle statuses (treating unknown values such as `active` or `archived` as non-current rather than `stable`), traverse `superseded_by` chains safely against loops and directory escapes, and distinguish **undefined** non-standard keys (`ttl`, `verified_at`, `review_by`, `replaced_by`) from forbidden errors per `SPEC.md` §4.1.

**Foundations Bridge:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) anchors the discrete graph-traversal and deterministic state-transition mechanics used to follow lifecycle chains without infinite loops.

## 🧠 Intuition First

Suppose an analyst asks an agent for "Acme Retail Gross Margin" in December 2026. The bundle holds two files:

- `metrics/gross-margin-legacy.md` (`status: deprecated`, `superseded_by: gross-margin.md`, `stale_after: "2025-01-01"`)
- `metrics/gross-margin.md` (`status: stable`, `stale_after: "2027-12-31"`)

Without explicit freshness and lifecycle rules, three subtle operational failures creep in:

1. **Relative TTL Drift (`ttl: 90d`):** Relative timers break the moment a bundle is unpacked from a tarball or cloned onto a fresh machine whose file `mtime` resets to today. OKF v0.3 mandates an **absolute RFC 3339 instant** (`stale_after: "2027-12-31"`).
2. **Broken Replacement Chains:** Following `superseded_by` without cycle tracking or hop limits hangs an agent forever on `A -> B -> A`, while following unvalidated strings allows `superseded_by: ../../.env` to escape the bundle root.
3. **Confusing Undefined Keys with Hard Errors:** A partner team exports `review_by: "2027-01-01"` or `status: archived`. A brittle validator crashes; an OKF v0.3 consumer preserves unknown keys cleanly, treats unrecognized `status` as `unknown` (non-current), and emits advisory warning **`W150`** so engineers spot typos without halting ingestion.

```mermaid
flowchart TB
    DOC["Parsed OkfDocument"] --> FRESH["1. Freshness Gate: is_stale(fm, as_of)"]
    FRESH -->|"Absent"| F_NONE["Not Stale (no stale_after)"]
    FRESH -->|"now < stale_after"| F_OK["Fresh"]
    FRESH -->|"now >= stale_after"| F_EXP["Stale (Validator Info I205)"]
    FRESH -->|"Malformed RFC 3339"| F_BAD["Fail Non-Fresh (Stale + Error E212)"]

    DOC --> LIFE["2. Lifecycle Gate: effective_status(fm)"]
    LIFE -->|"Absent or stable"| S_STAB["stable (Rank 3)"]
    LIFE -->|"draft"| S_DRAFT["draft (Rank 2)"]
    LIFE -->|"deprecated + superseded_by"| FWD["resolve_superseded_chain (max_hops=16)"]
    LIFE -->|"Other (active, archived, superseded)"| S_UNK["unknown / Non-Current (Rank 0 + W150)"]
    FWD -->|"Cycle or > max_hops"| CYC["Raise SupersededCycleError (E230)"]
    FWD -->|"Escape .. or Dotfile"| ESC["Raise PathSecurityError (E230)"]
    FWD -->|"Clean Target"| REP["Forward Consumer to Active Replacement"]
```

## Absolute Freshness (`stale_after`) & Fail-Non-Fresh Semantics

`okf_lab.trust.is_stale(frontmatter, *, as_of=None)` evaluates `stale_after` deterministically in UTC:

| `stale_after` Input | Evaluated Against `as_of = 2026-12-11T00:00:00Z` | `is_stale()` Output | Validator Code |
| :--- | :--- | :--- | :---: |
| *(omitted or `""`)* | No expiry declared | `(False, "no stale_after")` | — |
| `"2027-12-31"` | `2026-12-11 < 2027-12-31T00:00:00Z` | `(False, "fresh")` | — |
| `"2025-01-01"` | `2026-12-11 >= 2025-01-01T00:00:00Z` | `(True, "stale since 2025-01-01")` | **`I205`** (info) |
| `"2026-12-11"` | Boundary `now >= stale_after` (inclusive) | `(True, "stale since 2026-12-11")` | **`I205`** (info) |
| `"next-quarter"` (malformed) | Fails RFC 3339 parsing -> **fail non-fresh** | `(True, "malformed stale_after: ...")` | **`E212`** (error) |

> [!NOTE]
> **Stale Does Not Mean False:** In OKF v0.3, `is_stale() == True` signals *"verify before relying blindly"* (emitting informational `I205`), not *"delete this concept"*. Freshness is orthogonal to trust: a `human-reviewed` concept can become stale and still remain valuable with an explicit caveat.

## Lifecycle `status` & Cycle-Safe `superseded_by` Forwarding

`okf_lab.trust.effective_status(frontmatter)` enforces OKF v0.3's closed three-value lifecycle semantics while handling unfamiliar values safely:

- **Absent or `"stable"` -> `"stable"`** (Rank `3`): Production-ready active knowledge.
- **`"draft"` -> `"draft"`** (Rank `2`): Work in progress (e.g., `policies/revenue-recognition.md`).
- **`"deprecated"` -> `"deprecated"`** (Rank `1`): Retired concept (e.g., `metrics/gross-margin-legacy.md`); consumers follow `superseded_by` when present.
- **Any other value (`"active"`, `"archived"`, `"superseded"`) -> `"unknown"`** (Rank `0`): Treated strictly as **non-current** (emits warning `W150`) so consumers never mistake `"archived"` for `"stable"`.

When `status == "deprecated"` and `superseded_by` is present, `okf_lab.paths.resolve_superseded_chain(concepts_by_id, start_id, *, max_hops=16)`:

1. Resolves file-relative paths (`"gross-margin.md"` or `"../metrics/gross-margin.md"` relative to `PurePosixPath(current_id).parent`), leading-`/` bundle-root paths (`"/metrics/gross-margin.md"`), and bare concept IDs (`"metrics/gross-margin"`).
2. Strips `.md` suffixes and rejects `..` escapes above bundle root or hidden dot-segments with **`PathSecurityError`** (`E230`).
3. Tracks visited IDs in a set and caps hops at `max_hops = 16`, raising **`SupersededCycleError`** (`E230`) with the full chain (`a -> b -> a`) if a cycle or runaway chain appears.
4. Returns `(final_concept_id, visited_chain)`. Setting `superseded_by` when `status != "deprecated"` triggers validator warning **`W140`**.

### Multi-Hop `superseded_by` Normalization Table

Because deprecated concepts can point across subdirectories or chain across multiple versions (`v1 -> v2 -> v3`), `resolve_superseded_chain()` normalizes three valid target styles consistently:

| Starting Concept ID | `superseded_by` Value | Normalized Next Concept ID | Notes |
| :--- | :--- | :--- | :--- |
| `metrics/gross-margin-legacy` | `gross-margin.md` | `metrics/gross-margin` | File-relative sibling in `metrics/` (preferred v0.3 style) |
| `legacy/gross-margin-v1` | `../metrics/gross-margin.md` | `metrics/gross-margin` | File-relative cross-directory traversal staying within bundle |
| `legacy/gross-margin-v1` | `/metrics/gross-margin.md` | `metrics/gross-margin` | Leading-`/` bundle-root target |
| `metrics/gross-margin-v1` | `../../.env` | Raises **`PathSecurityError`** | Escape above bundle root or hidden dot-segment rejected fail-closed |

When a consumer lands on a deprecated concept, the recommended UX is to load the **final resolved replacement** (`metrics/gross-margin`) while printing a one-line audit note showing the forwarded path (`metrics/gross-margin-legacy -> metrics/gross-margin`).

## Undefined Non-Standard Keys (`SPEC.md` §4.1) vs. Forbidden Keys

Engineers migrating from custom internal metadata schemas frequently assume keys like `ttl`, `verified_at`, `review_by`, or `replaced_by` are *forbidden* in OKF v0.3. That assumption is incorrect:

- **`SPEC.md` §4.1 (Open Extension Rule):** Producers may include additional keys at any level (using `x-<producer>-<name>` to avoid future spec collisions), and conformant consumers **must not reject** a bundle solely because it contains unrecognized keys.
- **Advisory Hint (`W150`):** `okf_lab.validator` flags common typo/legacy keys (`ttl`, `verified_at`, `review_by`, `replaced_by`, `expires_at`, `last_verified`, `valid_until`) and non-standard `status` values (`active`, `archived`, `superseded`) with **warning `W150`** (`ok=True` in default mode, `ok=False` under `--strict`), warning authors that OKF v0.3 consumers ignore those keys without breaking bundle compatibility.

## Code Walkthrough (`okf_lab.trust` & `okf_lab.paths`)

```python
import datetime
from pathlib import Path
from okf_lab.parser import parse_okf_file
from okf_lab.paths import SupersededCycleError, resolve_superseded_chain
from okf_lab.scanner import scan_bundle
from okf_lab.trust import effective_status, is_stale

bundle = Path("data/bundles/acme_retail_v03")
as_of = datetime.datetime(2026, 12, 11, tzinfo=datetime.UTC)
docs = {
    e.concept_id: parse_okf_file(bundle, bundle / e.rel_path)
    for e in scan_bundle(bundle)
}

legacy = docs["metrics/gross-margin-legacy"]
stale_flag, reason = is_stale(legacy.frontmatter, as_of=as_of)
final_id, chain = resolve_superseded_chain(docs, "metrics/gross-margin-legacy")
assert stale_flag is True and effective_status(legacy.frontmatter) == "deprecated"
assert final_id == "metrics/gross-margin" and chain == ["metrics/gross-margin-legacy", "metrics/gross-margin"]

# Malformed stale_after fails non-fresh; unknown status becomes non-current
assert is_stale({"stale_after": "next-quarter"}, as_of=as_of)[0] is True
assert effective_status({"status": "archived"}) == "unknown"
```

## 💥 Break-It Lab: Four Freshness & Lifecycle Hazards

Run `demo.py` to test four real lifecycle failure modes deterministically:

1. **Circular `superseded_by` Chain (`A -> B -> A`):** Verified caught by `resolve_superseded_chain()` raising `SupersededCycleError` and by `validate_bundle()` emitting error **`E230`**.
2. **Escaping `superseded_by` Traversal (`../../.env`):** Verified blocked with `PathSecurityError` (`E230`).
3. **`superseded_by` on a `stable` Concept (`W140`):** Declaring `superseded_by` while `status: stable` leaves consumers confused; `validate_bundle()` emits warning **`W140`**.
4. **Non-Standard Keys (`ttl`, `replaced_by`, `status: archived`) (`W150`):** Confirming `validate_bundle(strict=False)` remains **`ok=True`** (respecting `SPEC.md` §4.1) while emitting `W150` warnings and mapping `status: archived` to `"unknown"`.

## Lesson Files & Hands-On Commands

| File | Role |
| :--- | :--- |
| [`demo.py`](./demo.py) | Audits freshness (`I205`), statuses, and `superseded_by` forwarding across `acme_retail_v03`, then runs Break-It tests for `SupersededCycleError`, escape blocking, `W140`, and `W150` (`SPEC.md` §4.1). |
| [`demo.ipynb`](./demo.ipynb) | Five-badge portable notebook interactively testing `is_stale()`, `effective_status()`, `resolve_superseded_chain()`, and non-standard lifecycle keys. |
| [`exercise.py`](./exercise.py) | Learner starter stubs for `audit_freshness_and_lifecycle`, `follow_replacement_safely`, and `inspect_nonstandard_keys`. |
| [`solution.py`](./solution.py) | Complete reference solution passing all offline assertions (`--dry-run` default). |

```bash
cd workshops/open-knowledge-format
PYTHONDONTWRITEBYTECODE=1 uv run python 02_provenance_trust_freshness_and_lifecycle/02.3_freshness_staleness_and_lifecycle_forwarding/demo.py --dry-run
PYTHONDONTWRITEBYTECODE=1 uv run python 02_provenance_trust_freshness_and_lifecycle/02.3_freshness_staleness_and_lifecycle_forwarding/solution.py --dry-run
```

## Official OKF v0.3 Documentation

| Topic | Official Documentation Link |
| :--- | :--- |
| Freshness, Lifecycle & §4.1 Extension Rules | [Canonical `SPEC.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) |
| Spec Summary (`okf.md/spec`) | [OKF Specification (`okf.md/spec`)](https://okf.md/spec) |
| Consumer Freshness & Lifecycle Guidance | [Upstream `skills/okf-consume/references/trust.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/skills/okf-consume/references/trust.md) |
| Upstream Deprecated Concept Example | [Upstream `bundles/acme_retail/metrics/gross-margin-legacy.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/bundles/acme_retail/metrics/gross-margin-legacy.md) |

## Next Lesson

Advance to [Lesson 02.4 — Conflict Resolution & v0.2 to v0.3 Migration](../02.4_conflict_resolution_and_v02_to_v03_migration/README.md) to combine status, trust, freshness, and authorship recency into 4-level conflict resolution and run lossless migrations across both `legacy_v02_bundle/` and `acme_retail_v02_context_set/`.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
