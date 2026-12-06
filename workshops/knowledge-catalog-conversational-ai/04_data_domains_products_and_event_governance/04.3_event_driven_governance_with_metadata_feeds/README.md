# Lesson 04.3 — Event-Driven Governance with Metadata Feeds

**Foundations & Go Deeper:** Connect asynchronous event invalidation and schema-drift alerting to production agent operations in [LLMOps Lifecycle](../../../../learning/18-guardrails-security-and-llmops/05_llmops_lifecycle.ipynb).

## 🧠 Intuition First

Suppose you cache `lookup_context()` YAML payloads in Redis or Cloud Run memory for 24 hours so your conversational analytics agent responds quickly and stays inside Knowledge Catalog read quotas. At `14:05 UTC`, an Auto DQ scan on `ins_claims_txn` flips `data-quality-scorecard` to `passed=false`—or a steward deprecates a column in `fintech_loan_ledger`.

You have two terrible naive choices:

1. **Never cache:** Re-call `lookup_context()` on every user turn, adding RPC latency and quota pressure.
2. **Poll every table on a cron loop:** Waste thousands of API calls scanning unchanged entries while still serving stale context between polls.

Knowledge Catalog **Metadata Change Feeds (`metadataFeeds`)** give you the third, event-driven choice. Using `CatalogServiceClient.create_metadata_feed`, Knowledge Catalog publishes a lightweight, **signature-only** notification to your Cloud Pub/Sub topic (`kc-ai-metadata-feeds`, provisioned in `infra/main.tf`) whenever matching entries or aspects are created, updated, or deleted. Your subscriber deduplicates at-least-once deliveries, evicts **only** the affected entry from the LLM context cache, and hydrates the latest authoritative state via `lookup_entry` / `get_entry` when needed.

```mermaid
sequenceDiagram
  participant KC as "Knowledge Catalog (metadataFeeds)"
  participant PS as "Pub/Sub (kc-ai-metadata-feeds)"
  participant SUB as "Governance Subscriber (Idempotent)"
  participant CAT as "CatalogServiceClient (lookup_entry / get_entry)"
  participant CACHE as "LLM Context Cache (lookup_context YAML)"

  Note over KC,PS: "~10-min activation lag after create_metadata_feed()"
  KC->>PS: "Signature-only event (entry, changeType, updatedAspectKeys)"
  PS->>SUB: "At-least-once delivery (may duplicate / reorder)"
  SUB->>SUB: "Deduplicate key & check monotonic timestamp"
  SUB->>CACHE: "Evict stale entry YAML key immediately"
  SUB->>CAT: "Hydrate current entry & aspects (lookup_entry / get_entry)"
  CAT-->>SUB: "Authoritative Entry + DQ scorecard + overview"
  SUB->>CACHE: "Re-warm YAML (only if certified & DQ passed) or fire drift alert"
```

## Critical Semantics of `metadataFeeds`

Design every subscriber around four published operational contracts instead of guessing from generic webhook tutorials:

| Property | Contract | Why It Matters |
| :--- | :--- | :--- |
| **Activation lag** | **`~10-min` lag** after creation or update | Do not assume a feed created inside a test emits events 2 seconds later; wait or trigger synthetic contract unit checks in CI. |
| **Delivery guarantee** | **At-least-once** (duplicates and out-of-order arrivals occur) | Store processed event keys and compare entry `update_time` / event timestamps so an old event never overwrites newer state. |
| **Payload shape** | **Signature-only** (no full aspect JSON body!) | Keeps Pub/Sub messages small and avoids leaking restricted aspect data onto a broadly subscribed topic; always **hydrate** via `lookup_entry` or `get_entry`. |
| **Topic permissions** | Dataplex service agent needs `roles/pubsub.publisher` on `kc-ai-metadata-feeds` | Missing IAM grants drop notifications silently or surface in feed troubleshooting logs. |

### Why Signature-Only Payloads Improve Security

Because Pub/Sub notifications carry only **identifiers and change signatures** (entry resource name, `changeType` in `CREATE` / `UPDATE` / `DELETE`, changed aspect keys, and timestamp)—never the full aspect payload—a consumer **cannot** read restricted metadata simply by subscribing to `kc-ai-metadata-feeds`. Hydration via `CatalogServiceClient.lookup_entry` or `get_entry` re-enforces catalog IAM at read time, so unauthorized subscribers receive `PERMISSION_DENIED`.

### Creating a `MetadataFeed` with `CatalogServiceClient`

In `google-cloud-dataplex==2.22.0`, `dataplex_v1.MetadataFeed` configures three elements:

1. **`scope` (`MetadataFeed.Scope`):** Choose one of `organization_level=True`, `projects=[...]`, or `entry_groups=[...]`. Scope as narrowly as possible (`entry_groups` or single `projects`) to suppress noise.
2. **`filters` (`MetadataFeed.Filters`):** Narrow events by `entry_types`, `aspect_types` (for example `schema`, `overview`, `data-quality-scorecard`), and `change_types` (`CREATE`, `UPDATE`, `DELETE`).
3. **`pubsub_topic`:** Full resource name `projects/{project_id}/topics/kc-ai-metadata-feeds`.

```python
from google.cloud import dataplex_v1

feed = dataplex_v1.MetadataFeed(
    scope=dataplex_v1.MetadataFeed.Scope(
        projects=["projects/your-gcp-project-id"],
    ),
    filters=dataplex_v1.MetadataFeed.Filters(
        entry_types=["projects/dataplex-types/locations/global/entryTypes/bigquery-table"],
        aspect_types=[
            "projects/dataplex-types/locations/global/aspectTypes/schema",
            "projects/dataplex-types/locations/global/aspectTypes/overview",
            "projects/dataplex-types/locations/global/aspectTypes/data-quality-scorecard",
        ],
        change_types=[
            dataplex_v1.MetadataFeed.Filters.ChangeType.CREATE,
            dataplex_v1.MetadataFeed.Filters.ChangeType.UPDATE,
            dataplex_v1.MetadataFeed.Filters.ChangeType.DELETE,
        ],
    ),
    pubsub_topic="projects/your-gcp-project-id/topics/kc-ai-metadata-feeds",
    labels={"workshop": "kc-ai", "lesson": "04-3"},
)
```

### Operational Hydration-Rate & Cache-Hit Sizing

Suppose a catalog holds $N = 10{,}000$ entries, an event stream fires $e$ filtered updates per hour, and polling would scan every entry every $T_{\text{poll}}$ hours. The ratio of event-driven hydration RPCs to full-catalog polling RPCs is:

$$R_{\text{rpc}} = \frac{e}{N / T_{\text{poll}}}$$

When $N = 10{,}000$, $T_{\text{poll}} = 0.25\text{ h}$ (`40,000` polling RPCs/hr), and `e = 120` real metadata edits/hr, `metadataFeeds` cuts read RPCs by **`99.7%`** while shrinking staleness from 15 minutes to seconds:

```python
polling_rpcs_per_hr = 10_000 / 0.25  # 40,000
event_rpcs_per_hr = 120              # 120 (0.3% of polling cost)
reduction_pct = (1.0 - event_rpcs_per_hr / polling_rpcs_per_hr) * 100.0
```

## Idempotent Deduplication, Drift Alerts & Cache Invalidation

Every signature-only message flowing off `kc-ai-metadata-feeds` runs through a deterministic 4-step pipeline in `demo.py`:

1. **Deduplicate (`idempotency_key`):** Compute `(entry, change_type, event_time, tuple(sorted(changed_aspects)))`. Skip immediately if already processed.
2. **Reject out-of-order regressions:** Compare `event_time` against the last-applied timestamp for that `entry`. Drop older replays so delayed retries cannot resurrect a deleted aspect or stale `passed=true` DQ verdict.
3. **Evict incrementally:** Delete **only** `entry` from the `lookup_context` cache (on `DELETE`, evict and stop—do **not** call `lookup_entry` on a deleted entry, which wastes a `404` RPC!).
4. **Hydrate & classify drift:** On `CREATE` / `UPDATE`, call `lookup_entry` (or `get_entry`) to fetch the live aspect state; emit a structured drift notification whenever `schema` changes (breaking column drop/rename) or `data-quality-scorecard` changes (potential AI trust-gate trip).

## Step-by-Step Walkthrough

```bash
# Offline plan & validation: builds MetadataFeed proto and tests idempotent cache invalidation
uv run python 04_data_domains_products_and_event_governance/04.3_event_driven_governance_with_metadata_feeds/demo.py --print-plan
uv run python 04_data_domains_products_and_event_governance/04.3_event_driven_governance_with_metadata_feeds/demo.py --dry-run

# Live run: lists feeds and creates/deletes a temporary feed with validate_only=True
uv run python 04_data_domains_products_and_event_governance/04.3_event_driven_governance_with_metadata_feeds/demo.py

# Complete exercise.py, then verify reference solution.py
uv run python 04_data_domains_products_and_event_governance/04.3_event_driven_governance_with_metadata_feeds/solution.py --dry-run
```

## 💥 Break-It & Production Guardrails

- **Break-It 1 — Subscribing organization-wide with empty `filters`:** Leaving `entry_types` and `aspect_types` empty across an entire org floods `kc-ai-metadata-feeds` during bulk ETL loads, triggering a **hydration thundering herd** that exhausts `CatalogServiceClient` read quota. **Guardrail:** Filter strictly to high-signal `entry_types` and `aspect_types` (`schema`, `overview`, `data-quality-scorecard`) and add bounded backoff + jitter on hydration calls.
- **Break-It 2 — Expecting full aspect content inside the Pub/Sub message:** Reading `msg["aspects"]["overview"]["content"]` raises `KeyError` because `metadataFeeds` delivers **signature-only** payloads. **Guardrail:** Always treat Pub/Sub payloads as invalidation triggers and hydrate authoritative state via `lookup_entry` / `get_entry`.
- **Break-It 3 — Ignoring the `10-min` activation lag during CI smoke tests:** Asserting that an aspect edit appears on Pub/Sub 5 seconds after `create_metadata_feed` causes flaky failures. **Guardrail:** Provision feeds once in persistent infrastructure (`infra/`) rather than per-test, and wait out the 10-minute propagation window on initial setup.
- **Break-It 4 — Calling `lookup_entry` on `DELETE` events:** Hydrating deleted entries generates predictable `404 NotFound` errors that trigger Pub/Sub retry loops and poison dead-letter queues. **Guardrail:** Handle `DELETE` by evicting the cache key and `ack()`-ing immediately without calling `lookup_entry`.
- **Break-It 5 — Skipping `roles/pubsub.publisher` for the Dataplex service agent:** Feed creation or delivery fails when the Dataplex service agent cannot publish to `kc-ai-metadata-feeds`. **Guardrail:** Bind `roles/pubsub.publisher` narrowly to the topic (never project-wide) and attach a dead-letter topic to the consumer subscription.

## Lesson Artifacts & Exercise Guide

| File | Role | How to Run |
| :--- | :--- | :--- |
| `demo.ipynb` | Interactive notebook building `MetadataFeed`, replaying duplicate/reordered/delete events, and hydrating live entries | Open in any of the 5 badge runtimes |
| `demo.py` | Live-first CLI validating `MetadataFeed` filters and `ContextCacheInvalidator` state transitions | `uv run python demo.py --dry-run` |
| `exercise.py` | Learner stubs: `process_signature_batch` and `compute_polling_vs_feed_savings` | Deduplicate at-least-once events and skip `DELETE` hydration |
| `solution.py` | Reference batch processor confirming incremental eviction and `99.7%` RPC reduction | `uv run python solution.py --dry-run` |

### Expected Offline Verification Signal

Running `demo.py --dry-run` exits `0` offline and confirms:

- `pubsub_topic: "kc-ai-metadata-feeds"`, `activation_lag_minutes: 10`, `filtered_aspect_types: 3` (`schema`, `overview`, `data-quality-scorecard`).
- `event_outcomes`: `first_update: "evicted_and_queued_hydration"`, `duplicate_update: "duplicate_skipped"`, `reordered_stale_update: "stale_reordered_skipped"`.
- `claims_evicted: true`, `retail_still_cached: true` (proving incremental, single-key eviction rather than global cache flush), and `drift_alerts_emitted: 1`.

### Production Subscriber Architecture Checklist

1. Enable a Pub/Sub **dead-letter topic** (`max_delivery_attempts = 5`) so malformed messages never block healthy invalidations.
2. Persist `seen_keys` (with TTL exceeding the Pub/Sub `86400s` retention configured in `infra/main.tf`) and `last_event_epoch` in a shared store (Redis/Memorystore or Firestore) across Cloud Run replicas.
3. Coalesce bursts affecting the same `entry_name` over a short 2–5 second window before calling `lookup_entry` / `lookup_context` so bulk pipeline updates trigger one hydration per table.
4. Keep `roles/pubsub.publisher` granted solely on `kc-ai-metadata-feeds` to the Dataplex service agent, and alert on subscription `oldest_unacked_message_age`.

## Official Documentation Links

| Topic | Official Knowledge Catalog Page |
| :--- | :--- |
| Metadata change feeds architecture | [Metadata change feeds overview](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-feeds-overview) |
| Creating feeds & receiving Pub/Sub events | [Receive metadata notifications](https://docs.cloud.google.com/knowledge-catalog/docs/receive-metadata-notifications) |
| Troubleshooting delivery & IAM lag | [Troubleshoot metadata change feeds](https://docs.cloud.google.com/knowledge-catalog/docs/troubleshoot-metadata-change-feeds) |
| Re-hydrating AI context (`lookup_context`) | [Retrieve data context](https://docs.cloud.google.com/knowledge-catalog/docs/retrieve-data-context) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
