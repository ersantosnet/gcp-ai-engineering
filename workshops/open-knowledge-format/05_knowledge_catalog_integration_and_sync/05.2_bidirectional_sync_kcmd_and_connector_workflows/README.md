# 05.2 — Bidirectional Sync, `@google-cloud/kcmd` & Connector Workflows

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [08 · Hashing and similarity sketches](../../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb) · **Module Hub:** [Module 05 — Knowledge Catalog Integration & Sync](../README.md) · **Lecture:** [Lecture 05](../../lectures/05_knowledge_catalog_integration_and_sync.md) · **Cheatsheet:** [Quotas, Remote MCP & CLI Preview](../../cheatsheets/05_quotas_remote_mcp_and_cli_preview.md)

Publishing an Open Knowledge Format (OKF v0.3) bundle once is easy; keeping a Git repository and **Google Cloud Knowledge Catalog** synchronized across dozens of pull requests, renamed concepts, and team edits without hitting rate limits or leaving orphaned remote entries is an engineering discipline.

This lesson builds and audits an **idempotent, pure-Python `dataplex_v1` bidirectional sync workflow** (`diff_bundle_vs_catalog`, `push_bundle_to_catalog`, `pull_bundle_from_catalog`), contrasts per-file sync against Knowledge Catalog's **`1,500` write / `6,000` read req/min** quotas, demonstrates **docs-only** `@google-cloud/kcmd` previews (`command_builder()` — neutralizing the unscoped `kcmd` Kafka CLI package collision), bridges OKF `v0.2`↔`v0.3` Context Sets without mutating tool-managed `catalog.yaml`, and reviews Preview **Knowledge Studio** operational limits.

## 🧠 Intuition First

Why is naive "push every file on every commit" dangerous at enterprise scale?

1. **Unnecessary Write Churn:** Pushing unchanged concepts burns your **`1,500` write req/min** Dataplex quota, creates noisy Pub/Sub change-feed notifications, and increases latency. Canonical content fingerprinting (serializing `name`, `entry_source`, and `aspects` deterministically with `sort_keys=True`) lets `diff_bundle_vs_catalog()` skip every unchanged entry in $O(1)$ comparison time per concept.
2. **Silent Remote Orphans:** When an author deletes or renames `metrics/gross-margin-legacy.md` in Git, an additive-only uploader leaves the old Knowledge Catalog entry alive forever — poisoning `searchEntries` and `lookupContext` results. Explicit set-difference orphan detection (`remote_names - local_names`) surfaces stale remote entries cleanly for steward review.
3. **Per-File Quota Ceiling:** Upstream [`connectors/gcp-knowledge-catalog.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/connectors/gcp-knowledge-catalog.md) (`toolbox/mdcode`) candidly warns: *"Scale is untested beyond the 14-file demo. Push is per-file, and Dataplex enforces quotas."*

We can calculate the minimum per-file push duration for a bundle with $N_{\text{changed}}$ modified concepts under the Dataplex write quota $Q_w = 1{,}500\text{ req/min}$ (applying a safety factor $\rho = 0.70$ so CI sync never starves concurrent stewards):

$$T_{\text{push}} \ge \frac{N_{\text{changed}}}{\rho \cdot Q_w} \text{ minutes} = \frac{N_{\text{changed}}}{1{,}050} \text{ min}$$

```python
from okf_lab.catalog_bridge import DATAPLEX_READ_QUOTA_RPM, DATAPLEX_WRITE_QUOTA_RPM

safe_writes_per_min = int(0.70 * DATAPLEX_WRITE_QUOTA_RPM)  # 1,050 writes/min headroom
minutes_needed = 3_150 / safe_writes_per_min  # 3.0 min -> switch to bulk metadataJobs (05.4)
```

For small and medium OKF bundles (tens to low hundreds of concepts), fingerprint-diffed per-file `dataplex_v1` sync runs in seconds with near-zero churn. Above ~500 changed entries, teams switch to bulk GCS JSONL `metadataJobs` (covered in [Lesson 05.4](../05.4_bulk_metadata_jobs_feeds_mcp_and_change_requests/README.md)).

## Bidirectional Sync & Safe CLI Preview Architecture

```mermaid
flowchart TB
    GIT["Git OKF v0.3 Bundle (acme_retail_v03)"] --> FP["Canonical Fingerprint Diff (diff_bundle_vs_catalog)"]
    REMOTE["Knowledge Catalog EntryGroup okf-retail-v03 (us-central1)"] --> FP
    FP --> C["to_create (create_entry)"]
    FP --> U["to_update (update_entry)"]
    FP --> N["unchanged (0 RPCs)"]
    FP --> O["orphaned_remote (Steward Review)"]
    GIT --> MIG["okf_lab.migration (v0.3 <-> v0.2 Context Set)"]
    MIG --> CS["Context Set okf-retail-context-set (catalog.yaml Read-Only)"]
    CS --> KCMD["Docs-Only command_builder() Preview (executed=False, Scoped @google-cloud/kcmd)"]
```

### Pure-Python `dataplex_v1` Sync vs. Upstream `toolbox/mdcode` & `@google-cloud/kcmd`

| Sync Approach | Runtime Dependencies | OKF Coverage | Scale & Supply-Chain Posture |
| :--- | :--- | :--- | :--- |
| **`okf_lab.catalog_bridge` (GA Path A)** | Pure Python (`google-cloud-dataplex>=2.22.0`); runs across all `5` notebook runtimes | Native **OKF v0.3** (`7` upstream keys + `verified`, `status`, `stale_after`, `superseded_by`, `trust_tier`, `x-*`) + explicit orphan diff | Idempotent fingerprint diff respects `1,500` W / `6,000` R req/min; pairs with GCS JSONL `metadataJobs` for fleet scale |
| **Upstream `toolbox/mdcode` connector** | Bun / TypeScript | `7` core keys, ignores non-`.md` assets, relative links stored verbatim | Upstream doc notes verbatim: *"Scale is untested beyond the 14-file demo. Push is per-file, and Dataplex enforces quotas."* |
| **Scoped `@google-cloud/kcmd` (Preview Path B)** | Node.js CLI (**docs-only `command_builder()` preview in this workshop**) | Preview **OKF v0.2** Context Sets (`bundle/`, `_links.yaml`, read-only `catalog.yaml`) | Zero auto-executed subprocesses; avoids unscoped `kcmd` / `cengler/kcmd` Kafka CLI package collision (`F-07`) |

> [!WARNING]
> **Supply-Chain Warning (`F-07`) — Never Install Unscoped `kcmd`:** Google Cloud's Preview Context Set CLI is distributed strictly under the scoped package **`@google-cloud/kcmd`**. Unscoped `kcmd` collides with completely unrelated community packages — most notably the GitHub TypeScript Apache Kafka CLI (`cengler/kcmd`). Never auto-execute unpinned Node package runners or piped shell installers inside notebooks, scripts, or agent tools. Always inspect `command_builder()` previews (`executed: False`) and treat tool-managed `catalog.yaml` as strictly read-only.

### Preview Knowledge Studio Enrichment Bounds

When teams connect a Preview Context Set (`okf-retail-context-set`) to **Knowledge Studio** automated enrichment tasks, three verified platform limits and auto-publish quality gates apply:

| Knowledge Studio Control | Verified Limit / Default | Operational Consequence |
| :--- | :--- | :--- |
| **Target resources per enrichment task** | **`<= 500`** total resources (`1` enrichment task per context set) | Partition large data warehouses into domain-scoped context sets before creating an enrichment task |
| **`AgentTask` resources per project/region** | **`<= 100`** `AgentTask`s | Avoid spawning per-table tasks; group logically related datasets per domain |
| **Auto-publish confidence floor** | **`>= 0.85`** (85%) | Draft proposals below `0.85` require manual human steward review instead of auto-publishing |
| **Auto-publish evaluation regression ceiling** | **`<= 5 pp`** (5 percentage points) & **`0` invalid proposals** | Any candidate run that drops evaluation-set accuracy by more than `5 pp` blocks auto-publish automatically |

## Hands-On Walkthrough

Run [`demo.py`](./demo.py) in `--dry-run` mode to exercise all four sync and safety workflows completely offline:

1. **Idempotent Push & Second-Pass Zero-Diff Verification:** Seed a local in-memory catalog store, run `push_bundle_to_catalog()` twice, and confirm the first pass creates all `9` `acme_retail_v03` concepts while the second pass produces `0` creates, `0` updates, and `9` unchanged entries.
2. **Drift Update & Orphan Detection:** Mutate one remote entry and inject a stale deleted concept (`metrics/retired-kpi`), then call `diff_bundle_vs_catalog()` to verify exact `to_update` and `orphaned_remote` sets.
3. **Lossless Pull & v0.2↔v0.3 Context Set Bridge:** Pull entries back through `pull_bundle_from_catalog()` and run `migrate_v02_to_v03(..., dry_run=True)` over `data/bundles/acme_retail_v02_context_set/` without mutating read-only `catalog.yaml`.
4. **Docs-Only `@google-cloud/kcmd` Preview & Quota Budget:** Call `command_builder()` across `init`, `pull`, `status`, `push`, and `mcp` actions (`executed: False`), verify the unscoped `kcmd` / `cengler/kcmd` warning, and compute safe write throughput against `1,500` W / `6,000` R req/min quotas and Knowledge Studio's `500`-target / `0.85` / `5 pp` gates.

### Expected `--dry-run` Output Shape

```json
{
  "lesson": "05.2_bidirectional_sync_kcmd_and_connector_workflows",
  "dry_run": true,
  "quotas": {
    "write_req_per_min": 1500,
    "read_req_per_min": 6000,
    "upstream_demo_note": "Scale is untested beyond the 14-file demo"
  },
  "sync_idempotency": {
    "initial_dry_run_to_create": 9,
    "pass1_created": 9,
    "pass2_created": 0,
    "pass2_updated": 0,
    "pass2_unchanged": 9
  },
  "drift_and_orphan_detection": {
    "to_update": ["projects/acme-retail-demo/locations/us-central1/entryGroups/okf-retail-v03/entries/computations--gross-margin-period"],
    "orphaned_remote": ["projects/acme-retail-demo/locations/us-central1/entryGroups/okf-retail-v03/entries/metrics--retired-kpi"],
    "unchanged_count": 8
  }
}
```

### Operator Sync Checklist

Before running a live Path A sync from CI or a workstation, verify four invariants:

1. **Git PR validation passed:** Run `validate_bundle(..., strict=False)` cleanly before calling `push_bundle_to_catalog()`.
2. **Dry-run diff reviewed:** Inspect `to_create`, `to_update`, and `orphaned_remote` with `dry_run=True` so unexpected deletes or renames never leave stale remote entries.
3. **Quota headroom respected:** Keep per-file write batches below `70%` of `1,500` write req/min (`1,050` writes/min); switch batches of `>= 500` changed entries to GCS JSONL `metadataJobs` ([Lesson 05.4](../05.4_bulk_metadata_jobs_feeds_mcp_and_change_requests/README.md)).
4. **Scoped Preview CLI only:** If previewing Path B manually outside this workshop, install strictly `@google-cloud/kcmd` and never hand-edit `catalog.yaml`.

### Commands

```bash
cd workshops/open-knowledge-format

# 1. Run Lesson 05.2 bidirectional sync, orphan detection, and kcmd preview offline
uv run python 05_knowledge_catalog_integration_and_sync/05.2_bidirectional_sync_kcmd_and_connector_workflows/demo.py --dry-run

# 2. Verify exercise starter raises NotImplementedError
uv run python 05_knowledge_catalog_integration_and_sync/05.2_bidirectional_sync_kcmd_and_connector_workflows/exercise.py

# 3. Run the verified reference solution
uv run python 05_knowledge_catalog_integration_and_sync/05.2_bidirectional_sync_kcmd_and_connector_workflows/solution.py --dry-run
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive five-runtime notebook walkthrough.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `compute_sync_plan_and_quota(bundle_root, remote_entries, cfg)` — run `diff_bundle_vs_catalog()` and return the diff summary alongside estimated write minutes under `DATAPLEX_WRITE_QUOTA_RPM` (`1,500`) and a `recommend_bulk_import` flag (`True` when `len(to_create) + len(to_update) >= 500`).
2. `build_safe_kcmd_previews(bundle_path)` — generate docs-only previews via `command_builder()` for `"init"`, `"status"`, `"pull"`, and `"push"`, asserting `executed is False`, `"@google-cloud/kcmd"` package identity, and the `cengler/kcmd` collision warning.
3. `evaluate_knowledge_studio_gate(target_count, agent_task_count, confidence, eval_drop_pp, invalid_proposals)` — enforce Knowledge Studio's `<= 500` target cap, `<= 100` `AgentTask` cap, `>= 0.85` confidence, `<= 5.0` pp drop, and `0` invalid proposals.

Compare your implementation against [`solution.py`](./solution.py).

## 💥 Break-It & Operational Failure Traps

| Failure Mode | How It Happens | Production Impact | Prevention Pattern |
| :--- | :--- | :--- | :--- |
| **Unscoped `kcmd` Package Collision (`F-07`)** | Installing unscoped `kcmd` instead of scoped `@google-cloud/kcmd` | Pulls unrelated Kafka CLI (`cengler/kcmd`) or risks dependency confusion (`CWE-829`) | Use `command_builder()` docs-only preview in automation; pin scoped `@google-cloud/kcmd` manually |
| **Hand-Editing `catalog.yaml`** | Modifying tool-managed `catalog.yaml` in a Context Set branch | Corrupts sync state or triggers unexpected overwrite conflicts on next `kcmd pull`/`push` | Treat `catalog.yaml` strictly read-only (`okf_lab.migration` never mutates source `catalog.yaml`) |
| **Silent Orphan Accumulation** | Deleting a concept `.md` file in Git without reconciling remote entries | Agents keep retrieving retired metrics from Knowledge Catalog | Run `diff_bundle_vs_catalog()` in CI and review `orphaned_remote` before pruning |
| **Per-File Quota Exhaustion (`429`)** | Running naive per-file loops on thousands of concepts without fingerprinting | Exhausts `1,500` write req/min quota and stalls other teams sharing the region | Fingerprint-diff locally first; migrate batches `>= 500` entries to GCS JSONL `metadataJobs` (`05.4`) |
| **Over-Budget Knowledge Studio Run** | Pointing a single enrichment task at `800` BigQuery tables or ignoring an `8 pp` eval drop | Exceeds `500`-target cap or degrades agent accuracy silently | Enforce the `500`/`100`/`0.85`/`5 pp` gate prior to enabling auto-publish |

## Key Takeaways

- Canonical JSON fingerprinting (`diff_bundle_vs_catalog`) turns repeat syncs into zero-RPC no-ops and explicitly exposes `orphaned_remote` entries.
- Upstream per-file push workflows warn *"Scale is untested beyond the 14-file demo"*; always budget against `1,500` write / `6,000` read req/min quotas and switch to bulk `metadataJobs` for large fleets.
- Keep Preview `@google-cloud/kcmd` strictly scoped and docs-only in notebooks (`executed=False`), treat `catalog.yaml` as read-only, and gate Knowledge Studio auto-publish on `500` targets, `100` `AgentTask`s, `0.85` confidence, and `<= 5 pp` accuracy drop.

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| Context Sets & Management | [Context Sets](https://docs.cloud.google.com/knowledge-catalog/docs/context-sets) · [Manage Context Sets](https://docs.cloud.google.com/knowledge-catalog/docs/manage-context-sets) |
| Knowledge Studio & Enrichment Tasks | [Knowledge Studio](https://docs.cloud.google.com/knowledge-catalog/docs/knowledge-studio) · [About Enrichment Tasks](https://docs.cloud.google.com/knowledge-catalog/docs/about-enrichment-tasks) · [Manage Enrichment Runs](https://docs.cloud.google.com/knowledge-catalog/docs/manage-enrichment-runs) |
| Quotas & Dataplex RPC Reference | [Quotas & Limits](https://docs.cloud.google.com/knowledge-catalog/docs/quotas) · [Dataplex v1 RPC Reference](https://docs.cloud.google.com/knowledge-catalog/docs/reference/rpc/google.cloud.dataplex.v1) |
| Upstream OKF Knowledge Catalog Connector | [`connectors/gcp-knowledge-catalog.md`](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/connectors/gcp-knowledge-catalog.md) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
