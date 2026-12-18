---
marp: true
theme: default
paginate: true
header: "Open Knowledge Format (OKF v0.3) — Day 1 Deck"
footer: "Copyright 2026 Eri Santos · Apache-2.0"
---

# Open Knowledge Format (OKF) v0.3
### Day 1: Specification Anatomy, Provenance, Trust, Freshness & Migration

**Author:** Eri Santos
**Modules Covered:** `M01` Foundations & Spec Anatomy · `M02` Provenance, Trust, Freshness & Lifecycle

---

## Why Monolithic Prompts & Raw DDL Fail Agents

Handing an AI agent raw `CREATE TABLE` schemas or an unstructured wiki dump guarantees silent errors:

- **Dropped business logic:** Agents sum revenue without deducting all `4` COGS components (`product_cost`, `fulfillment_cost`, `shipping_cost`, `payment_fee`).
- **Stale definitions:** Deprecated KPI formulas linger in Confluence or RAG indexes with no machine-readable expiration date.
- **Unverified claims:** Draft agent-generated notes look identical to finance-signed definitions.
- **Vendor lock-in:** Metadata trapped inside a single catalog UI cannot move cleanly across Git, CI, laptops, and multi-cloud agents.

---

## Where OKF v0.3 Fits in the Agent Stack

Three complementary open file conventions keep responsibilities crisp:

| File Convention | Question Answered | Example |
| :--- | :--- | :--- |
| **`AGENTS.md`** | *How should the agent act?* | Workspace rules, safety boundaries, review workflow |
| **`SKILL.md`** | *How do we perform a task?* | Reusable runbooks (`okf-bundle-author`, `okf-trust-consumer`) |
| **OKF v0.3 Bundle** | *What exists and what do we know?* | Tables, KPIs, policies, trust tiers, and attested SQL contracts |

> If you can `cat` a file, you can read OKF. If you can `git clone` a repo, you can ship it.

---

## Core Design Principles & Non-Goals (`SPEC.md`)

- **Plain UTF-8 Markdown + YAML 1.2 frontmatter:** Zero required server, database, or proprietary SDK.
- **Open Type System:** `type` is the **sole always-required frontmatter key**; consumers accept unknown `type` values gracefully.
- **One Normative Type:** Only `type: Attested Computation` adds normative contract fields (`runtime`, `parameters`, `executor`, `attester`).
- **Explicit Non-Goals:** OKF does **not** define a closed ontology, mandate a query engine, replace Avro/Protobuf/OpenAPI schemas, or standardize attester ABI/sandboxing in v0.3.

---

## Knowledge Bundle Layout & File Classification

Directory structure defines hierarchy; Markdown links represent untyped directed relationships.

```text
acme_retail_v03/
├── index.md              # Bundle root metadata (okf_version: "0.3", title, description, license)
├── log.md                # Chronological audit trail (strictly NO frontmatter, newest-first)
├── README.md             # Non-concept .md (no type: key -> skipped with non-fatal W120)
├── tables/
│   ├── index.md          # Subdirectory index (strictly NO frontmatter -> E201 if violated)
│   └── orders.md         # Concept ID: tables/orders
└── metrics/
    ├── gross-margin.md
    └── gross-margin-legacy.md
```

- **Dot-prefixed paths** (`.git`, `.env`) are hidden and excluded.
- **Containment (`F-03`):** Always check `os.path.commonpath([root_real, cand_real]) == root_real` to block `..`, escaping symlinks, and sibling prefixes (`/bundle-evil`).

---

## YAML 1.2 SafeLoader & Dual Resource Caps (`01.3`)

Default `yaml.safe_load()` uses **YAML 1.1**, creating subtle bugs and security flaws:

- **YAML 1.1 trap:** Unquoted `yes`, `no`, `on`, `off` coerce to booleans; ISO dates coerce to Python `date` objects; duplicate keys silently overwrite earlier keys; anchors/aliases enable billion-laughs memory bombs.
- **OKF v0.3 `YAML12SafeLoader` defenses:**
  - Strips YAML 1.1 boolean and implicit timestamp resolvers (`yes`/`no`/`on`/`off` stay strings).
  - Enforces **dual caps:** `1 MiB` total file size (`stat().st_size` pre-read) + `64 KB` raw frontmatter cap.
  - Rejects duplicate keys (`DUPLICATE_KEY`), aliases (`YAML_ALIAS_FORBIDDEN`), custom tags (`!!python/object`), depth `> 16`, nodes `> 2,000`, and `4,300`-digit `int()` DoS.
  - Validates strict **RFC 3339** timestamps (`YYYY-MM-DD` -> `00:00:00Z`, or full datetime with explicit UTC offset; naive datetimes rejected).
  - Preserves all `x-<producer>-<name>` extension keys verbatim.

---

## v0.3 File-Relative Paths & `log.md` Conformance (`01.4`)

- **Breaking change from v0.2:**
  - Relative links (`../tables/orders.md`) resolve from the **containing file's directory** (native GitHub/editor behavior).
  - Leading-`/` links (`/tables/orders.md`) resolve from the **bundle root**.
  - Reject `[[wikilinks]]` and non-file schemes (`javascript:`, `data:`, `file:`, `http:`, `https:`) during local link traversal.
- **Root vs. Subdirectory `index.md`:**
  - Only bundle-root `index.md` may hold frontmatter (`okf_version: "0.3"`, `title`, `description`, `license`, `x-*`).
  - Subdirectory `index.md` and every `log.md` must have **zero frontmatter** (`E201` / `E202`).
- **`log.md`:** Newest-first `## YYYY-MM-DD` headings with `**Creation**`, `**Update**`, `**Deprecation**` bullets.

---

## The Five First-Class Properties of OKF v0.3 (`M02`)

1. **Provenance (`sources[]` + `[^id]` footnotes):** Objective credibility signals (`author`, `usage_count` + sibling `usage_window`, `last_modified`) — never subjective trust scores.
2. **Trust (`generated` + `verified[]`):** Derived strictly from **current** verification events (`verified[].at >= generated.at`).
3. **Freshness (`stale_after`):** Deterministic RFC 3339 instant (`now >= stale_after`); malformed values fail **non-fresh**.
4. **Lifecycle (`status` + `superseded_by`):** `draft`, `stable` (default), `deprecated`, or unknown (-> non-current) with cycle-safe forwarding.
5. **Attestation (`Attested Computation`):** Runtime verification separating definition review from calculation fidelity (Day 2).

---

## Actor Schemes, Trust Tiers & the Trivial-Edit Rule (`02.2`)

| Actor Format | Classification | Current Trust Tier | Rule |
| :--- | :---: | :---: | :--- |
| `human:<id>` | Human | **`human-reviewed`** | Sole scheme granting human review |
| `team:<id>` | Team | **`machine-confirmed`** | Group labels never claim individual review |
| `process:<id>` | Process | **`machine-confirmed`** | Automated CI / DQ checks |
| `<producer>/<version>` | Producer | **`machine-confirmed`** | Enrichment agents & scripts |
| *(none current)* | — | **`unverified`** | Historical-only events emit `I204` |

- **Trivial-Edit Rule:** Formatting, whitespace, and link rewrites do **not** bump `generated.at`. Substantive formula/schema edits **must** bump `generated.at`, demoting older verifications to historical (`I204`).

---

## Freshness, Lifecycle & Non-Standard Keys (`02.3`)

- **Freshness (`stale_after`):** Absolute UTC instant — means *"check again"*, not *"false"*, and is independent of trust tier.
- **Cycle-Safe `superseded_by`:** Follow forwarding addresses iteratively with a visited set (`max_hops = 16`); cycles raise `SupersededCycleError`, escaping paths raise `PathSecurityError`.
- **Non-Standard Keys (`SPEC.md` §4.1):** Keys like `verified_at`, `ttl`, `review_by`, `replaced_by` or status values like `active`/`archived`/`superseded` are **not forbidden** (consumers must preserve unknown keys), but they are **not defined** in OKF v0.3:
  - Unknown `status` strings behave as non-current (`unknown`).
  - Ignored freshness keys emit advisory warning `W150`.

---

## Four-Level Conflict Precedence (`02.4`)

When two concepts make conflicting claims, rank deterministically:

1. **Lifecycle `status`:** `stable` `>` `draft` `>` `deprecated` `>` `unknown`
2. **Trust Tier:** `human-reviewed` `>` `machine-confirmed` `>` `unverified`
3. **Freshness:** non-stale (`now < stale_after`) `>` stale (`now >= stale_after`)
4. **Authorship Recency:** newest `generated.at` descending

> Example: A `stable`, `machine-confirmed` (`team:finance-ops`) policy outranks an `unverified` `draft` policy, and a `stable` metric outranks `gross-margin-legacy.md` (`deprecated`, `I204`, stale).

---

## Lossless OKF v0.2 ↔ v0.3 Migration (`02.4`)

Why bridge v0.2 and v0.3? Upstream OKF is **`v0.3`** (Nov 18, 2026), while Google Cloud Knowledge Catalog Preview Context Sets currently target **`v0.2`** (Nov 24, 2026).

- **`okf_lab/migration.py`** upgrades both generic `legacy_v02_bundle/` and `acme_retail_v02_context_set/`:
  - Reads tool-managed `catalog.yaml` **strictly read-only** (never mutates source).
  - Maps v0.2 `provenance` -> `generated` + `sources` (recording `x-okf-migrated-from: "0.2"`).
  - Converts boolean `verified: true` + `attestation` -> `verified: [{ by: "team:<attestation>", at: <date> }]`.
  - Rewrites bundle-root paths to v0.3 file-relative paths and projects `_links.yaml` edges cleanly.
  - Supports inverse v0.3 -> v0.2 Context Set export (`agents.md`, `assets/`, `documents/concepts/`, `_links.yaml`).

---

## Day 1 Checkpoint & Lab Verification

Before moving to Day 2, verify all `8` Module `01`–`02` labs pass offline:

- `01.1`–`01.4`: Bundle classification, `YAML12SafeLoader` (`yes`/`no`/`on`/`off`), dual caps, `/bundle-evil` confinement, `log.md`.
- `02.1`–`02.4`: Footnote provenance, `team:` -> `machine-confirmed`, trivial-edit rule, `I204`, `superseded_by` cycle guard, 4-level conflict resolution, and `v0.2`↔`v0.3` migration.

```bash
# From workshops/open-knowledge-format/:
cd workshops/open-knowledge-format
PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest tests/test_okf_lab.py -q
```
