# Lesson 06.4 — Eventarc, Cloud Workflows, Cloud Run Jobs & Keyless CI/CD

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
**Execution Tag:** `LIVE-OPT-IN` · **Break-It Lab:** `#11` (Infinite Eventarc Trigger Recursion) · **Region:** `us-central1`
**Navigation:** [← Lesson 06.3](../06.3_orchestration_pipelines_yaml_dbt_and_hybrid_handoff/README.md) | [Module 06](../README.md) | [Lecture 06](../../lectures/06_orchestration_composer_pipelines_and_cicd.md) | [ADR 06](../../architectures/06_orchestration_eventarc_and_keyless_cicd_adr.md) | [Official References](../../references/README.md)

---

## Overview

Not every Lakehouse pipeline needs a `24/7` Airflow environment or a distributed Spark cluster. Sporadic partner file drops (`< 2 GB` Parquet/JSONL) and governance triggers reacting to catalog schema edits fit a **scale-to-zero serverless architecture**: **Eventarc** routes Cloud Storage `object.v1.finalized` events and **Knowledge Catalog Metadata Change Feeds** into **Cloud Workflows**, which guards against duplicates and launches JVM-free **Cloud Run Jobs** micro-ETL (`PyIceberg`, `deltalake`, `DuckDB`). This lesson builds [`workflow.yaml`](./workflow.yaml), reproduces and fixes **Break-It `#11`** (an infinite Eventarc recursion loop caused by writing Silver outputs back into a watched bucket without a prefix filter or idempotency ledger), and authors [`cloudbuild.yaml`](./cloudbuild.yaml)—a **keyless CI/CD** pipeline using **Workload Identity Federation (WIF)**, **Cloud Build Private Pools**, **Artifact Registry**, **SLSA Level `3`** provenance, and **Binary Authorization** scoped accurately to container runtimes (**Cloud Run Jobs**, **GKE workers**, and **Studio containers**).

> [!NOTE]
> `06.4` is a non-SQL **`LIVE-OPT-IN`** lesson. Workflow YAML auditing, Break-It `#11` recursion detection, idempotent routing verification, and Cloud Build SLSA Level `3` / Binary Authorization scope checks all run offline at `\$0`.

## 🧠 Intuition First

Imagine attaching a motion-activated camera to a robotic arm whose job is to wave a flag whenever the camera snaps a photo. The first passerby triggers the camera; the arm waves the flag; the camera mistakes the waving flag for a new passerby and snaps again—forever, until your battery (or cloud billing budget) hits zero.

An **unfiltered Eventarc bucket trigger** behaves identically. When a workflow triggers on `google.cloud.storage.object.v1.finalized` across an entire Lakehouse bucket and writes its curated Parquet output back into that same bucket, every write emits a fresh `finalized` event with a higher GCS object `generation`. Even with a fan-out factor of just $k = 2$ output Parquet partitions per execution, total runaway invocations after $d$ recursive hops explode geometrically:

$$N_{\text{runs}}(d) = \sum_{i=0}^{d} k^{i} = \frac{k^{d+1} - 1}{k - 1}$$

At $k = 2$ and $d = 12$ hops—reachable in under two minutes on Cloud Run Jobs—a single accidental file drop spawns `8,191` container runs! Fixing Break-It `#11` takes two orthogonal circuit breakers: (1) a **strict disjoint prefix filter** (accept only `^bronze/incoming/.+\.(parquet|jsonl|csv)$`, write exclusively to `silver/curated/`), and (2) a **generation-keyed idempotency ledger** (`bucket/object#generation`) so at-least-once Eventarc retries never re-run completed jobs.

```python
k, hops = 2, 12
runaway_runs = (k ** (hops + 1) - 1) // (k - 1)
print(f"Fan-out k={k} over {hops} unfiltered hops -> {runaway_runs:,} invocations (vs 1 with prefix + ledger)")
```

> **Math Intuition & Go Deeper:** Connect geometric growth, hashing keys, and distributed deduplication to the [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md) and [Hashing and Similarity Sketches](../../../../learning/00-math-for-ai/08_hashing_and_similarity_sketches.ipynb).

## Architecture: Event-Driven Serverless Lakehouse & Keyless Supply Chain

```mermaid
flowchart TB
    subgraph Triggers["Event Sources (us-central1)"]
        GCS["GCS Bucket<br/>object.v1.finalized<br/>(bronze/incoming/*.parquet)"]
        MCF["Knowledge Catalog<br/>Metadata Change Feed<br/>(Pub/Sub Signature-Only)"]
    end

    subgraph Control["Eventarc + Cloud Workflows (workflow.yaml)"]
        EA["Eventarc Trigger"]
        PF["Prefix Recursion Guard<br/>(Allow bronze/incoming/ · Block silver/gold/)"]
        LED["Idempotency Ledger<br/>(BQ bucket/object#generation)"]
        HYD["entries.get Hydration<br/>(dataplex.googleapis.com/v1 + x-goog-user-project)"]
    end

    subgraph Compute["Serverless Micro-ETL"]
        CRJ["Cloud Run Job<br/>(PyIceberg / DuckDB -> silver/curated/)"]
    end

    subgraph Supply["Keyless CI/CD (cloudbuild.yaml)"]
        WIF["External Git OIDC -> WIF<br/>(Zero Static SA Keys)"]
        CB["Cloud Build Private Pool<br/>(requestedVerifyOption: VERIFIED · SLSA L3)"]
        AR["Artifact Registry + Vuln Scan<br/>(Immutable Digest)"]
        BA["Binary Authorization Attestor<br/>(Cloud Run / GKE / Studio ONLY)"]
    end

    GCS --> EA
    MCF --> EA
    EA --> PF --> LED --> CRJ
    CRJ -.->|"Writes silver/curated/<br/>(Blocked by Prefix Guard)"| GCS
    EA --> HYD
    WIF --> CB --> AR --> BA -->|"Deploy Verified Digest"| CRJ
```

## Core Concepts & Production Controls

### 1. Eventarc + Cloud Workflows + Cloud Run Jobs Micro-ETL

For small-to-medium files (`MB`s to low `GB`s), launching a distributed Spark batch incurs startup overhead exceeding actual compute time. [`workflow.yaml`](./workflow.yaml) coordinates a clean serverless pipeline:

1. **Event routing (`route_event_source`):** Switches on CloudEvents `type` between `google.cloud.storage.object.v1.finalized` and `google.cloud.pubsub.topic.v1.messagePublished`.
2. **Prefix recursion guard (`enforce_prefix_recursion_guard`):** Accepts only `^bronze/incoming/.+\.(parquet|jsonl|csv)$` and explicitly rejects `silver/`, `gold/`, and `_ledger/`.
3. **Parameterized idempotency ledger (`check_idempotency_ledger` + `record_idempotency_claim`):** Uses BigQuery named parameters (`@idem_key`—never raw SQL string interpolation) with `maximumBytesBilled = "104857600"` (`100 MiB`) keyed on `bucket/object_name#generation` so Eventarc's at-least-once delivery remains strictly idempotent.
4. **Resilient Cloud Run Job execution (`launch_cloud_run_micro_etl`):** Invokes `googleapis.run.v2.projects.locations.jobs.run` with exponential backoff (`max_retries: 3`, `initial_delay: 2`, `max_delay: 30`), passing `SOURCE_GCS_URI` and strictly separate `TARGET_GCS_PREFIX` (`gs://<bucket>/silver/curated/`).

### 2. Knowledge Catalog Metadata Change Feeds (`projects.locations.metadataFeeds`)

Knowledge Catalog streams near-real-time `CREATE`, `UPDATE`, and `DELETE` notifications for catalog entries and aspects to a Pub/Sub topic (`pubsubTopic`), scoped by `organizationLevel`, `projects`, or `entryGroups` and filtered by `entryTypes`, `aspectTypes`, and `changeTypes`. Account for **four operational contracts** in your Cloud Workflows handler:

- **Activation latency:** Newly created feeds take up to **`10` minutes** to activate; never treat silence during minute `1`–`9` as a broken IAM binding.
- **Signature-only payloads:** Notifications omit full aspect JSON bodies (and exclude generic storage aspects). [`workflow.yaml`](./workflow.yaml) skips hydration on `DELETE` events and calls `GET https://dataplex.googleapis.com/v1/{entryName}?view=FULL` (`entries.get`) with `OAuth2` auth and `x-goog-user-project` on `CREATE`/`UPDATE`.
- **At-least-once & unordered delivery:** Deduplicate using `mcf:<messageId>` and compare entry `updateTime` timestamps before overwriting downstream indexes.
- **Event-driven governance uses:** Automatically kick off profiling/data-quality scans, synchronize external search catalogs, or alert stewards when sensitive aspect tags change.

### 3. Keyless Cloud Build, WIF, SLSA Level 3 & Binary Authorization Scope

[`cloudbuild.yaml`](./cloudbuild.yaml) enforces Google Cloud software supply-chain security controls with zero static credentials:

| Supply-Chain Control | Exact Setting in `cloudbuild.yaml` | Why It Matters |
| :--- | :--- | :--- |
| **Keyless Authentication** | Dedicated `serviceAccount` + `_WIF_PROVIDER` (`workloadIdentityPools`) | External CI (e.g., GitHub Actions OIDC) exchanges short-lived federated tokens; zero downloadable service account JSON keys. |
| **VPC-SC Build Isolation** | `options.pool.name: "${_WORKER_POOL}"` (Cloud Build Private Pool) | Runs container builds and validation inside a private network compatible with VPC Service Controls. |
| **SLSA Level `3` Provenance** | `options.requestedVerifyOption: VERIFIED` + `CLOUD_LOGGING_ONLY` | Generates authenticated, non-falsifiable build provenance attesting builder identity and source revision. |
| **Immutable Digest Pinning** | Captures `RepoDigests[0]` (`@sha256:...`) into `/workspace/micro_etl_digest.txt` | Eliminates mutable `:latest` or branch-tag substitution attacks between scan, attest, and deploy. |
| **Vulnerability Scanning** | `gcloud artifacts docker images describe --show-package-vulnerability` | Audits OS and language packages in Artifact Registry before signing attestations. |
| **Binary Authorization** | `gcloud container binauthz attestations sign-and-create` + `--binary-authorization=default` | KMS-signed cryptographic attestation required at deploy time (supports dry-run audit mode first and GKE Continuous Validation). |

> [!IMPORTANT]
> **Accurate Binary Authorization Scope Boundary:** Google Cloud documents Binary Authorization deploy-time attestation and Continuous Validation for **Cloud Run (Services and Jobs), GKE, Cloud Service Mesh, and Google Distributed Cloud**. In this Lakehouse platform, Binary Authorization governs **`cloud-run-jobs`**, **`gke-workers`**, and **`studio-containers`**. It does **not** enforce deploy-time admission checks directly on **Managed Service for Apache Spark**, **Dataflow**, or **Cloud Composer** managed runtimes running outside GKE/Cloud Run—protect those engines via VPC Service Controls, Artifact Registry IAM, pinned immutable digests, and Dataform/Orchestration Pipelines GitOps review.

## Break-It Lab `#11`: Infinite Eventarc Trigger Recursion

### Failure Mode

1. An engineer creates a bucket-wide Eventarc trigger listening to `google.cloud.storage.object.v1.finalized` on `<project>-lakehouse-ws` without an object-prefix guard.
2. The Cloud Run Job reads `bronze/incoming/orders.parquet` (`generation=1`) and writes curated output back to `bronze/incoming/curated_1.parquet` (`generation=2`)—or writes to `silver/curated/` while the trigger still matches the entire bucket.
3. GCS fires a new `object.v1.finalized` event for every newly written object, driving unbounded workflow executions, Cloud Run billing spikes, and BigQuery quota exhaustion.

### Root Cause & Exact Fix

1. **Prefer separate buckets** (dedicated Bronze bucket vs. Silver bucket) whenever organizational topology allows—making recursion structurally impossible at the trigger layer.
2. When sharing a single HNS bucket with Managed Folders (`bronze/`, `silver/`, `gold/`), enforce **both** a strict Eventarc/Workflow regex prefix guard (`^bronze/incoming/.+\.(parquet|jsonl|csv)$`) rejecting `silver/`, `gold/`, and `_ledger/`, **and** a strictly disjoint output prefix (`silver/curated/`).
3. Record every `bucket/object#generation` key inside a parameterized **idempotency ledger** before launching the Cloud Run Job so duplicate deliveries return `SKIPPED_DUPLICATE_IDEMPOTENT`.

## Enterprise Integration Comparison

| Pattern | Primary Service | When to Pick |
| :--- | :--- | :--- |
| **Lakehouse file & metadata micro-ETL** | Eventarc + Cloud Workflows + Cloud Run Jobs | GCS object arrival, Knowledge Catalog Metadata Change Feeds, lightweight `PyIceberg`/`DuckDB` transforms. |
| **Multi-engine scheduled batch ETL** | Orchestration Pipelines YAML / Cloud Composer `3` | Spark + BigQuery + `dbt` + Dataform pipelines with backfills, SLAs, and OpenLineage. |
| **Enterprise API & SaaS orchestration** *(comparison only)* | Apigee / Application Integration | External partner API monetization, rate limiting, OAuth mediation, and SaaS ERP webhook routing into Pub/Sub or GCS. |

## Repository Files in This Lesson

| File | Role |
| :--- | :--- |
| [`workflow.yaml`](./workflow.yaml) | Cloud Workflows YAML implementing the `bronze/incoming/` prefix guard, parameterized BigQuery idempotency ledger, Cloud Run Jobs retry dispatch, and Knowledge Catalog MCF `entries.get` hydration. |
| [`cloudbuild.yaml`](./cloudbuild.yaml) | Keyless WIF Cloud Build pipeline with Private Pool, SLSA Level `3` (`VERIFIED`), Artifact Registry digest pinning, vulnerability scan, and container-scoped Binary Authorization. |
| [`demo.ipynb`](./demo.ipynb) | Interactive 5-badge notebook triggering Break-It `#11` (`raises-exception` cell), proving prefix + ledger termination, and auditing `cloudbuild.yaml`. |
| [`demo.py`](./demo.py) | CLI script running `trace_eventarc_dispatch()` and `audit_keyless_cloudbuild()` offline. |
| [`exercise.py`](./exercise.py) | Exercise stub: implement `evaluate_event_and_supply_chain(workflow_path, cloudbuild_path)`. |
| [`solution.py`](./solution.py) | Reference auditor and `route_gcs_object_event()` idempotent router enforcing disjoint prefixes and container-only Binary Authorization targets. |

## How to Run & Verify

```bash
# 1. Offline plan & local contract validation ($0, zero GCP APIs needed)
PYTHONDONTWRITEBYTECODE=1 ../../.venv/bin/python -B demo.py --print-plan
PYTHONDONTWRITEBYTECODE=1 ../../.venv/bin/python -B demo.py
PYTHONDONTWRITEBYTECODE=1 ../../.venv/bin/python -B solution.py

# 2. Preview exercise TODOs (bare invocation raises NotImplementedError)
PYTHONDONTWRITEBYTECODE=1 ../../.venv/bin/python -B exercise.py --print-plan

# 3. Run Module 06 offline contract tests for Lesson 06.4
PYTHONDONTWRITEBYTECODE=1 ../../.venv/bin/pytest -p no:cacheprovider ../../tests/test_orchestration_artifacts.py -k 06_4 -q
```

## Official Documentation Links

- [Knowledge Catalog Metadata Change Feeds Overview](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-feeds-overview) — Pub/Sub scoping, filters, `10`-minute activation, and signature-only payload contract.
- [Knowledge Catalog Metadata Change Workflows](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-workflows) — Automating downstream actions from catalog change notifications.
- [Eventarc Overview](https://docs.cloud.google.com/eventarc/docs/overview) — Event routing for Cloud Storage, Pub/Sub, and Cloud Audit Logs.
- [Cloud Workflows Overview](https://docs.cloud.google.com/workflows/docs/overview) — Serverless state orchestration, retry policies, and HTTP/connector calls.
- [Cloud Run Jobs](https://docs.cloud.google.com/run/docs/create-jobs) — Containerized batch and micro-ETL execution with `--binary-authorization`.
- [Cloud Build Overview](https://docs.cloud.google.com/build/docs/overview) — Private pools, `requestedVerifyOption: VERIFIED`, and SLSA Level `3` build provenance.
- [Binary Authorization Overview](https://docs.cloud.google.com/binary-authorization/docs/overview) — Cryptographic deploy-time attestation for Cloud Run, GKE, Cloud Service Mesh, and Google Distributed Cloud.
- [Lakehouse IAM and Access Control](https://docs.cloud.google.com/lakehouse/docs/iam-and-access-control) & [Audit Logs](https://docs.cloud.google.com/lakehouse/docs/view-audit-logs) — Least-privilege runtime identities and Cloud Audit Log traceability.

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
