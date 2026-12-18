# 05.1 — OKF to Knowledge Catalog Architecture & Mapping

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [07 — Vectorized vs. Row-Based Processing](../../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb) · **Module Hub:** [Module 05 — Knowledge Catalog Integration & Sync](../README.md) · **Lecture:** [Lecture 05](../../lectures/05_knowledge_catalog_integration_and_sync.md) · **ADR:** [ADR-05](../../architectures/05_adr_dual_path_knowledge_catalog_bridge.md)

Storing Open Knowledge Format (OKF v0.3) bundles in Git makes every business definition reviewable and portable, yet enterprise data platforms need a centralized, IAM-governed serving index that spans BigQuery, Cloud Storage, Looker, and hundreds of downstream AI agents. **Google Cloud Knowledge Catalog (formerly Dataplex Universal Catalog)** provides that serving plane through **two distinct architectural paths**:

1. **GA Path A (`okf-retail-v03` + custom `AspectType` `okf-concept-v03`):** Native OKF v0.3 representation stored directly inside a GA regional `EntryGroup` (`us-central1`), preserving every trust, lifecycle, staleness, attestation, and `x-*` extension field under full enterprise compliance controls.
2. **Preview Path B (`okf-retail-context-set`, `type="context-set"`):** Managed Context Sets (Preview, launched November 24, 2026) targeting OKF v0.2 layouts (`agents.md`, `assets/`, `documents/concepts/`, `_links.yaml`, and tool-managed read-only `catalog.yaml`).

Choosing the wrong path — or exceeding undocumented payload limits and naming rules — causes immediate compliance rejections or silent metadata truncation in production.

## 🧠 Intuition First

Think of **Git** as the **authoring ledger** (where engineers write, review, and version OKF Markdown files) and **Knowledge Catalog** as the **compiled search index** (where agents query definitions under IAM enforcement). Just as vectorized columnar storage packs homogeneous typed columns into fixed-size memory blocks while leaving free-form blobs out-of-line, Knowledge Catalog splits every OKF concept into **three structured storage slots**:

1. **Native Entry Metadata (`Entry.entry_source`):** Indexed fields (`display_name` from `title`, `description`, `resource`, and `tags[]` projected as `"true"` entry labels `<= 128` chars each) power fast predicate filtering in `searchEntries`.
2. **Custom Structured Aspect (`okf-concept-v03`, `Aspect.data`):** Holds typed OKF v0.3 governance fields (`concept_id`, `type`, `status`, `trust_tier`, `generated`, `sources`, `verified`, `stale_after`, `superseded_by`, `runtime`, `parameters`, `executor`, `attester`, `extensions`) under a strict **`120 KB` UTF-8 JSON cap** (note that system `schema` and `data-profile` aspects are exempt, with `data-profile` capped at **`1 MB`**).
3. **Markdown Narrative Aspect (`dataplex-types.global.overview`, `overview.content`):** Holds the Markdown prose body under a strict **`100 KiB` (`102,400` bytes) cap**.

We can model the exact Path A payload budget headroom for any concept $c$ before making a single RPC call:

$$B_{\text{aspect}}(c) = \text{bytes}\big(\text{JSON}(\text{Aspect.data}(c))\big) \le 120{,}000 \text{ B}, \qquad B_{\text{overview}}(c) = \text{bytes}\big(\text{body}(c)\big) \le 102{,}400 \text{ B}$$

```python
import json
from okf_lab.catalog_bridge import ASPECT_DATA_MAX_BYTES, OVERVIEW_MAX_BYTES

aspect_bytes = len(json.dumps(aspect_data, ensure_ascii=False, sort_keys=True).encode("utf-8"))
overview_bytes = len(doc.body.encode("utf-8"))
assert aspect_bytes <= ASPECT_DATA_MAX_BYTES and overview_bytes <= OVERVIEW_MAX_BYTES
```

Checking these bounds locally in Python eliminates wasted network retries and prevents partial writes from failing halfway through a deployment.

## Dual-Path Architecture & Compliance Gate

```mermaid
flowchart TB
    OKF["OKF v0.3 Bundle (acme_retail_v03)"] --> GATE{"Compliance Gate: VPC-SC, CMEK, DRZ, AXT, or Assured Workloads?"}
    GATE -->|"Any Control Required (Fail-Closed)"| PA["GA Path A: EntryGroup okf-retail-v03 + AspectType okf-concept-v03 (us-central1)"]
    GATE -->|"None Required (Exploratory)"| CHOICE{"Need Native OKF v0.3 Trust and Attestation?"}
    CHOICE -->|"Yes"| PA
    CHOICE -->|"Preview Context Set OK"| MIG["okf_lab.migration (v0.3 -> v0.2 Context Set)"]
    MIG --> PB["Preview Path B: EntryGroup okf-retail-context-set (type=context-set)"]
    PA --> SLOT1["Entry.entry_source: title, description, resource, tags <= 128 chars"]
    PA --> SLOT2["Aspect okf-concept-v03: JSON <= 120 KB (schema/data-profile exempt 1 MB)"]
    PA --> SLOT3["Aspect overview: Markdown body <= 100 KiB"]
```

### Path A (GA) vs. Path B (Preview) Comparison Matrix

| Dimension | Path A — Custom `okf-concept-v03` `AspectType` (GA) | Path B — Managed Context Sets (Preview) |
| :--- | :--- | :--- |
| **Launch Stage** | Core Dataplex / Knowledge Catalog `v1` APIs are **GA** (`requestBatchMetadataChange` is Preview). | **Preview** (launched November 24, 2026). |
| **OKF Format Version** | Native **OKF v0.3** with lossless round-trip via `okf_lab.catalog_bridge`. | **OKF v0.2** (`agents.md`, `assets/`, `documents/concepts/`, `_links.yaml`, read-only `catalog.yaml`). |
| **7 Upstream Keys + v0.3 Extensions** | Maps `title`, `description`, `tags`, `resource`, `type`, `generated`, `sources` **plus** `verified`, `status`, `stale_after`, `superseded_by`, `runtime`, `parameters`, `executor`, `attester`, `trust_tier`, and arbitrary `x-*` extensions. | Stores progressive-disclosure documents and query templates; requires `okf_lab.migration` to preserve v0.3 fields across versions. |
| **Compliance Posture** | Inherits GA project controls (VPC-SC, CMEK, regional DRZ, Access Transparency, Assured Workloads). | Preview Knowledge Studio and enrichment tasks **exclude** VPC-SC, CMEK, DRZ, **Access Transparency (AXT)**, and **Assured Workloads** (FedRAMP/CJIS/IL4-5/HIPAA). |
| **Resource Region Anchor** | Anchored to `cfg.resource_region` (`us-central1`), distinct from `GOOGLE_CLOUD_LOCATION=global` (Gemini) and `OKF_BQ_LOCATION=US` (BigQuery). | Regional `EntryGroup` (`us-central1`) with `type="context-set"`. |

### Exact AIP-122 Resource Naming Boundaries

A subtle production mistake is assuming all Knowledge Catalog resource IDs share the same character set. Our workshop standardizes on **uniform hyphens** across every resource (`okf-retail-v03`, `okf-concept-v03`, `okf-retail-context-set`), while documenting the exact API contract:

| Resource Identifier | Exact AIP-122 Character Rule | Valid Examples | Invalid Example |
| :--- | :--- | :--- | :--- |
| `entryGroupId`, `aspectTypeId`, `glossaryId` | `[a-z0-9_-]` (lowercase letters, digits, **hyphens and underscores**, `1`–`63` chars; system groups start with `@` like `@bigquery`) | `okf-retail-v03`, `okf_retail_v03`, `okf-concept-v03` | `OKF-Retail` (uppercase) |
| `entryLinkId`, `dataProductId`, `dataAssetId` | Strictly **hyphens only** (RFC-1034 `^[a-z][a-z0-9-]{0,62}$`, **no underscores**) | `okf-orders-join`, `retail-margin-dp` | `okf_orders_join` (underscore rejected) |
| `dlp_template_id`, `model_armor_template_id` | Strictly **hyphens only** (`^[a-z][a-z0-9-]{0,62}$`) | `okf-workshop-dlp-deid`, `okf-workshop-ma-guard` | `okf_dlp_deid` (underscore rejected) |

> [!IMPORTANT]
> **Five-Control Preview Compliance Gate (`check_preview_compliance_gate`):** Before enabling Preview Path B or Knowledge Studio enrichment tasks on any project, evaluate all five excluded controls — `vpc_sc`, `cmek`, `drz`, `access_transparency`, and `assured_workloads`. If **any** control is required, the gate returns `(False, blockers)` and the architecture must stay strictly on **GA Path A**.

## Hands-On Walkthrough

Run [`demo.py`](./demo.py) in default `--dry-run` mode to execute the full Path A vs. Path B architectural check completely offline:

1. **Compliance Gate Sweep:** Evaluate `check_preview_compliance_gate()` across a regulated healthcare/fintech profile (VPC-SC + CMEK + Assured Workloads -> blocked -> GA Path A required) versus an exploratory sandbox profile (zero restricted controls -> Preview Path B permitted).
2. **AIP-122 Naming Audit:** Validate `okf-retail-v03`, `okf-concept-v03`, and `okf-retail-context-set` against `DATAPLEX_GROUP_ASPECT_ID_RE` and `AIP122_HYPHEN_RE`, demonstrating why `okf_orders_join` fails RFC-1034 hyphen-only validation for `entryLinkId`/`dataProductId`.
3. **Lossless OKF v0.3 Round-Trip Mapping:** Map every concept in `data/bundles/acme_retail_v03/` through `map_okf_doc_to_catalog_entry()` and reconstruct each concept back via `map_catalog_entry_to_okf_doc()`, verifying `100%` preservation of `type`, `status`, `trust_tier`, `verified`, `sources`, `stale_after`, and `x-*` extensions alongside exact `Aspect.data` and `overview.content` byte counts.
4. **Payload Cap Enforcement:** Confirm that an oversized `Aspect.data` payload (`> 120,000` bytes) and an oversized `overview.content` body (`> 102,400` bytes) fail fast with `ValueError`.

### Expected `--dry-run` Output Shape

```json
{
  "lesson": "05.1_okf_to_knowledge_catalog_architecture_and_mapping",
  "dry_run": true,
  "path_a_resources": {
    "entry_group": "projects/acme-retail-demo/locations/us-central1/entryGroups/okf-retail-v03",
    "aspect_type": "projects/acme-retail-demo/locations/us-central1/aspectTypes/okf-concept-v03",
    "resource_region": "us-central1",
    "bq_location": "US",
    "llm_location": "global"
  },
  "compliance_gate": {
    "regulated_preview_allowed": false,
    "regulated_blockers": ["access_transparency", "assured_workloads", "cmek", "drz", "vpc_sc"],
    "sandbox_preview_allowed": true,
    "sandbox_blockers": []
  },
  "mapped_concepts_count": 9,
  "all_round_trips_lossless": true
}
```

### Live-GCP Provisioning Check (`infra/main.tf`)

When you transition from offline `--dry-run` validation to a live Google Cloud project, Terraform (`infra/main.tf`) provisions both GA Path A containers in `us-central1` (`okf-retail-v03` and `okf-concept-v03`) while keeping Gemini inference on `global` and BigQuery `okf_workshop` on `US`. Verify that your three regional planes never cross before running `push_bundle_to_catalog(..., dry_run=False)`.

### Commands

```bash
cd workshops/open-knowledge-format

# 1. Run the Lesson 05.1 architecture and mapping demonstration offline
uv run python 05_knowledge_catalog_integration_and_sync/05.1_okf_to_knowledge_catalog_architecture_and_mapping/demo.py --dry-run

# 2. Verify the student starter raises NotImplementedError before completion
uv run python 05_knowledge_catalog_integration_and_sync/05.1_okf_to_knowledge_catalog_architecture_and_mapping/exercise.py

# 3. Run the reference solution offline
uv run python 05_knowledge_catalog_integration_and_sync/05.1_okf_to_knowledge_catalog_architecture_and_mapping/solution.py --dry-run
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive five-runtime notebook walkthrough.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `select_catalog_integration_path(...)` — invoke `check_preview_compliance_gate()` and return `"path_a_ga"` whenever any compliance control is required (or native v0.3 trust/attestation is needed), otherwise `"path_b_preview"`, alongside the sorted blocker list.
2. `validate_resource_naming(resource_ids)` — enforce `DATAPLEX_GROUP_ASPECT_ID_RE` on `entry_group_id` / `aspect_type_id` and strict `AIP122_HYPHEN_RE` on `entry_link_id` / `data_product_id` / `data_asset_id`.
3. `audit_bundle_catalog_mapping(bundle_root, cfg)` — map every concept in `acme_retail_v03` with `map_okf_doc_to_catalog_entry()`, reconstruct it with `map_catalog_entry_to_okf_doc()`, verify `concept_id`/`type`/`status` round-trip equality, and report byte usage against `ASPECT_DATA_MAX_BYTES` (`120 KB`) and `OVERVIEW_MAX_BYTES` (`100 KiB`).

Compare your results against [`solution.py`](./solution.py).

## 💥 Break-It & Failure Traps

| Failure Scenario | Trigger | Observed Failure / Risk | Guardrail in `okf_lab` |
| :--- | :--- | :--- | :--- |
| **Preview Compliance Violation** | Enabling Knowledge Studio / Path B on a HIPAA Assured Workloads or CMEK project | Regulatory non-compliance: Preview excludes VPC-SC, CMEK, DRZ, Access Transparency, and Assured Workloads | `check_preview_compliance_gate()` returns `(False, blockers)` and forces GA Path A |
| **Oversized `Aspect.data` (`> 120 KB`)** | Embedding full raw CSV samples or bloated JSON inside a custom aspect | Dataplex RPC `400 INVALID_ARGUMENT` rejecting aspect write (only `schema`/`data-profile` get `1 MB` exemption) | `map_okf_doc_to_catalog_entry()` measures UTF-8 JSON bytes and fails fast before any RPC |
| **Oversized `overview.content` (`> 100 KiB`)** | Dumping an entire multi-chapter handbook into one OKF concept body | Truncation or API rejection on `dataplex-types.global.overview` | `map_okf_doc_to_catalog_entry()` enforces `<= OVERVIEW_MAX_BYTES` (`102,400` B) |
| **Underscore in `entryLinkId` / `dataProductId`** | Reusing snake_case BigQuery table names (`orders_to_cogs`) as a Data Product or EntryLink ID | HTTP `400` AIP-122 naming rejection (`entryGroupId`/`aspectTypeId` allow `_`, but `entryLinkId`/`dataProductId`/`dataAssetId` are hyphens-only) | Uniform hyphenated resource naming validated by `AIP122_HYPHEN_RE` |
| **Tag Label > 128 Chars** | Putting a long narrative sentence inside YAML `tags:` | Entry label validation error on `Entry.entry_source.labels` | `map_okf_doc_to_catalog_entry()` rejects tags `> MAX_LABEL_LEN` (`128` chars) |
| **Region Plane Mismatch** | Creating `EntryGroup` in `global` or `US` instead of `us-central1` | `400` location error or broken cross-plane lookups | `cfg.entry_group_name` and `cfg.aspect_type_name` anchor strictly to `cfg.resource_region` (`us-central1`) |

## Key Takeaways

- **GA Path A (`okf-retail-v03` + `okf-concept-v03`)** is the default enterprise architecture for native OKF v0.3 metadata and regulated workloads requiring VPC-SC, CMEK, DRZ, Access Transparency, or Assured Workloads.
- **Preview Path B (`okf-retail-context-set`)** is strictly gated behind `check_preview_compliance_gate()` and targets OKF v0.2 layouts bridged via `okf_lab.migration`.
- Enforcing `120 KB` `Aspect.data`, `100 KiB` `overview.content`, `128`-char `"true"` tag labels, and exact AIP-122 naming locally catches catalog errors at zero cloud cost.

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| Knowledge Catalog Overview & Aspects | [Introduction](https://docs.cloud.google.com/knowledge-catalog/docs/introduction) · [About Aspects](https://docs.cloud.google.com/knowledge-catalog/docs/about-aspects) · [System Aspect Types](https://docs.cloud.google.com/knowledge-catalog/docs/system-aspect-types) |
| Context Sets & Security Compliance | [Context Sets](https://docs.cloud.google.com/knowledge-catalog/docs/context-sets) · [Security, Privacy & Compliance](https://docs.cloud.google.com/knowledge-catalog/docs/security-privacy-compliance) · [VPC-SC](https://docs.cloud.google.com/knowledge-catalog/docs/vpc-sc) · [CMEK](https://docs.cloud.google.com/knowledge-catalog/docs/cmek) |
| Naming Guidelines & Quotas | [Resource Guidelines (AIP-122)](https://docs.cloud.google.com/knowledge-catalog/docs/guidelines-resources) · [Quotas & Limits](https://docs.cloud.google.com/knowledge-catalog/docs/quotas) |
| Upstream OKF Knowledge Catalog Connector | [`connectors/gcp-knowledge-catalog.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/connectors/gcp-knowledge-catalog.md) · [OKF Specification (`okf.md/spec`)](https://okf.md/spec) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
