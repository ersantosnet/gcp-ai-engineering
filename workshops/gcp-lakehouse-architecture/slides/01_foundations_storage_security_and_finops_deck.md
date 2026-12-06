---
marp: true
theme: default
paginate: true
---

# Deck 01 — Lakehouse Foundations, Storage Physics, Zero-Trust & FinOps

**Google Cloud Lakehouse Architecture Mastery (`Modules 00–02`)**

- **Scope:** Setup Compass (`00`) · Storage & Format Physics (`01.1`–`01.4`) · Resource Hierarchy, Security, FinOps & Managed DR (`02.1`–`02.4`)
- **Dual-Location Spine:** Writable `us-central1` (`biglake.us-central1.rep.googleapis.com`) · Read-only `US` Public Datasets (`gs://lakehouse-public-data`, `gs://biglake-public-nyc-taxi-iceberg`)
- **Canonical Models:** `gemini-3.8-flash` · `gemini-3.5-flash-lite` · `gemini-4-argon` · `gemini-embedding-2` (`global`) · `gemini-3.8-live` (`us-central1`)
- **Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) (`Apache-2.0` · `Copyright 2026 Eri Santos`)
- **Companions:** [Instructor Guide](../INSTRUCTOR_GUIDE.md) · [Cheatsheet 01](../cheatsheets/01_lakehouse_archetypes_storage_and_iceberg_matrix.md) · [Cheatsheet 02](../cheatsheets/02_iam_agent_identity_vpc_sc_and_security_checklist.md)

<!-- Speaker note: Welcome participants, confirm dual-location discipline (us-central1 writable vs. US public datasets), and highlight the 100% JVM-free Python 3.12 toolchain. -->

---

## Slide 2 — Three-Layer Workshop Topology & 7-Dimension Spine (`Module 00`)

```mermaid
flowchart LR
    L0["Layer 0: Compass Notebook<br/>& Studio 127.0.0.1:8092"] --> L1["Layer 1: Lectures, ADRs,<br/>Cheatsheets, Slides & Refs"]
    L1 --> L2["Layer 2: lakehouse_lab Runtime,<br/>Org-Policy Terraform & Fixtures"]
    L2 --> L3["Layer 3: 10 Modules · 40 Lessons<br/>41 Five-Badge Notebooks"]
```

- **Live-First Guarded Execution:** Every lesson provides `--print-plan` (`USD 0` offline), `--sql-dry-run` (`USD 0` live byte estimate), and guarded default execution (`maximum_bytes_billed >= 50 MiB`, `100 MiB` default).
- **Explicit Execution Tags:** `LIVE-CORE` (default regional infrastructure), `LIVE-OPT-IN` (4 default-off Terraform flags), and `LIVE-EXTERNAL` (cross-cloud / on-prem connectors).
- **Deterministic Teardown:** `infra/bootstrap_lakehouse.py` and `infra/teardown_lakehouse.py` track state under an `fcntl.flock` ledger to guarantee `remaining_active: 0`.

<!-- Speaker note: Emphasize that zero Java/JDK is needed locally and all 4 optional Terraform modules default to false for zero idle cost. -->

---

## Slide 3 — Five Google Cloud Lakehouse Archetypes (`01.1`)

| Archetype | Storage & Format | Primary Write Engines | Multi-Engine Openness |
| :--- | :--- | :--- | :--- |
| **1. BigQuery Native** | Colossus / Capacitor | BigQuery SQL, Storage Write API | Read via Storage Read API |
| **2. BQ Managed Iceberg** | Customer GCS / Parquet + Iceberg | BigQuery DML, Pub/Sub, Dataflow | Open Iceberg snapshots |
| **3. Iceberg REST (`P.C.N.T`)** | Customer GCS / Iceberg v2 & v3 | Spark, Flink, Trino, PyIceberg, BQ DML | Full open `v1/restcatalog` |
| **4. External (Delta 4.0 UniForm)** | Customer GCS / Delta + UniForm | Spark, `deltalake`, Dataflow | Iceberg & Delta readers |
| **5. Object Tables / `ObjectRef`** | Customer GCS / Unstructured | Apps, STS, Cloud Run, Eventarc | Multimodal SQL + ML reads |

- **Scope Boundaries:** Apache Hudi stays a migration source; **Managed Service for Apache Spark** supersedes legacy GCE Dataproc (YARN) for new Lakehouse jobs; OLTP DBA tuning remains in operational DB teams.

<!-- Speaker note: Walk left-to-right on openness vs. managed convenience. Most enterprises mix Archetype 1/2/3/5 inside one platform rather than picking a single winner. -->

---

## Slide 4 — Dual-Location & Regional Iceberg REST Endpoints (`01.1` & `01.4`)

| Plane | Location | Endpoint / Warehouse | Caller-Pays Header |
| :--- | :---: | :--- | :--- |
| **Writable Spine** | `us-central1` | `https://biglake.us-central1.rep.googleapis.com/iceberg/v1/restcatalog` | `x-goog-user-project` + `vended-credentials` |
| **Public Warehouse 1** | `US` | `gs://lakehouse-public-data` (`22` namespaces incl. `tpc_ds_1g`, `ml_datasets`, `geo_us_boundaries`) | `x-goog-user-project` (global REST endpoint) |
| **Public Warehouse 2** | `US` | `gs://biglake-public-nyc-taxi-iceberg` (`public_data.nyc_taxicab`, `nyc_taxicab_2021`) | `x-goog-user-project` (global REST endpoint) |

- **Regional Coverage:** Single-region endpoints span Americas, Europe, Asia, and Middle East (`biglake.{region}.rep.googleapis.com`).
- **Spark `rest.auth.type` Split:** Pass `google` in interactive `spark-sql`, and `org.apache.iceberg.gcp.auth.GoogleAuthManager` in Managed Spark sessions/batches.

<!-- Speaker note: Remind learners that gs://lakehouse-public-data and gs://biglake-public-nyc-taxi-iceberg live in US multi-region; joining them with us-central1 tables triggers Break-It #1. -->

---

## Slide 5 — Cloud Storage Physics: HNS, Rapid Cache & WORM (`01.2`)

- **Hierarchical Namespace (`HNS`):** Configured at bucket creation (`UBLA = true` required); delivers `O(1)` atomic directory renames and up to `8x` higher initial QPS for Spark, Iceberg, and GCS FUSE.
- **Managed Folders:** Folder-scoped IAM (`bronze/`, `silver/`, `gold/`) on both flat and `HNS` buckets without bucket sprawl.
- **Rapid Cache *(formerly Anywhere Cache)*:** Zonal SSD read cache slashing repeat-read latency and inter-zone/multi-region egress (`USD 0.045/GiB-mo` illustrative list rate).
- **Autoclass & Bucket Lock (WORM):** Automatic storage-class cooling with zero retrieval fees; permanent retention lock for regulated Bronze archives (never lock ephemeral workshop buckets!).
- **Dual-Region Turbo Replication:** `<= 15 min` RPO target for cross-region object availability supporting Lakehouse Managed DR.

<!-- Speaker note: Highlight that HNS cannot be retrofitted onto an existing flat bucket; it is a mandatory Day-0 Terraform setting. -->

---

## Slide 6 — Capacitor Billing & `RANGE` Temporal SCD2 (`01.3` · Break-It `#1`)

- **Formula #1 (`physical_vs_logical_breakeven`):**
  - Illustrative `us-central1` rates: `LOGICAL` active `$0.02/GiB-mo` vs. `PHYSICAL` active `$0.04/GiB-mo`.
  - Break-even ratio: `compression_ratio > 2 * (1 + time_travel_ratio + fail_safe_ratio)`.
- **Break-It `#1` — Two Failure Modes:**
  1. **Cross-Location Join Crash:** Joining `US` public datasets directly against `us-central1` writable tables fails immediately (caught early by `sql_guard.detect_cross_location_join`).
  2. **High-Churn `PHYSICAL` Spike:** Frequent `MERGE` / `TRUNCATE` staging tables inflate 7-day Time Travel + 7-day Fail-Safe physical bytes — keep high-churn staging datasets on `LOGICAL`.
- **Native `RANGE` SCD Type 2:** Half-open `RANGE<DATE>` / `RANGE<TIMESTAMP>` columns paired with `RANGE_INTERSECT`, `RANGE_SESSIONIZE`, and `GAP_FILL`.

<!-- Speaker note: Show how a 4x compressed archive saves money on PHYSICAL, whereas a high-churn staging table with 1.5x Time Travel overhead loses money on PHYSICAL. -->

---

## Slide 7 — Iceberg v3 `.puffin` DVs, Table Options & Rules (`01.4` · Break-It `#2`)

| Compaction Mode | Delete Representation | Write Cost | Read Merge Overhead |
| :--- | :--- | :--- | :--- |
| **Copy-on-Write (`cow`)** | Full Parquet file rewrite | High on sparse updates | `1.0x` (none) |
| **v2 Merge-on-Read (`mor`)** | Positional / equality delete files | Low | Grows with uncompacted deletes |
| **v3 Deletion Vectors (`v3_dv`)** | Roaring-bitmap `.puffin` sidecar | Minimal | Low (`O(1)` bitmap lookup) |

- **Automated Maintenance (`table-options`):** `gcp.biglake.table-management.enabled = 'true'` (requires `gcp.biglake.bigquery-dml.enabled = 'true'`) delivers `256 MB` file compaction and `5`-day default snapshot GC (`zstd`/`snappy`).
- **Break-It `#2`:** (a) Small-file storm (`64`–`100` live files + `100k` analytical planning curve), (b) **Auto-GC skips snapshots referenced by active WAP tags/branches**, and (c) `table-rules` rejects `..` / sibling-bucket path escapes (`validate_table_rule_path`).

<!-- Speaker note: Mention Iceberg v3 also brings native VARIANT and geospatial types. Note that custom write.data.path interactions with table-rules should be verified in target environments before production use. -->

---

## Slide 8 — Resource Hierarchy, Networking & Multi-Tenancy (`02.1`)

```mermaid
flowchart TB
    Org["Organization<br/>Org Policies & Zero Static SA Keys"] --> FStore["Folder: Platform Storage<br/>Buckets · KMS · Catalogs"]
    Org --> FComp["Folder: Domain Compute<br/>BQ Slots · Spark · Dataflow · Agents"]
    Org --> FNet["Folder: Shared VPC Host<br/>PGA Subnets · PSC · Secure Web Proxy"]
    FNet --> FComp
    FComp -->|"Credential Vending / Scoped IAM"| FStore
```

- **Compute-vs.-Storage Split:** Isolates storage blast radius and CMEK keys from compute burst projects and simplifies FinOps chargeback.
- **Multi-Tenancy Spectrum:** **Silo** (dedicated project/key for regulated tenants), **Pool** (shared tables + `tenant_id` RLS for high-count SaaS), **Bridge** (shared control plane + dedicated Managed Folders/keys for tier-1 tenants).

<!-- Speaker note: Note that infra/modules/org_hierarchy/ provides optional opt-in Terraform templates (default false) for folders, custom constraints, PAM, and VPC-SC Dry-Run. -->

---

## Slide 9 — IAM, Agent Identity, CAA, IAP & Credential Vending (`02.2` · Break-It `#3`)

| Layer | Primitive | Key Capability |
| :--- | :--- | :--- |
| **Access Policy** | IAM Allow/Deny & **UAP** *(Preview)* | Up to `100` rules, `5` policy bindings |
| **Agent Principal** | **IAM Agent Identity** *(GA)* | SPIFFE ID, 3LO Auth Manager, dual attribution, `PAB` |
| **Token Binding** | **CAA for Agents** & **IAP for Agents** | `mTLS` + **RFC 9449 DPoP** sender-constrained tokens |
| **Table Storage Auth** | Lakehouse ACLs (`etag`) + **Credential Vending** | Short-lived table-scoped GCS tokens (`vended-credentials`) |
| **Admin Elevation** | **PAM JIT** + Policy Simulator / Analyzer | Time-bound break-glass approval + 90-day log replay |

- **Break-It `#3` (Bucket Backdoor):** Direct bucket-level `roles/storage.objectViewer` bypasses Lakehouse table ACLs and Managed Folder boundaries — audit and revoke bucket-wide grants before relying on Credential Vending!

<!-- Speaker note: Stress dual attribution in IAM Agent Identity: Cloud Audit Logs capture both the agent SPIFFE principal and the delegated human user. -->

---

## Slide 10 — VPC-SC, Encryption, Secret Drift & GDPR (`02.3` · Break-It `#4a`)

- **VPC-SC (`Dry-Run` -> `Enforced`):**
  - Watch `restricted.googleapis.com` VIP coverage; include `containerfilesystem.googleapis.com` for Image Streaming.
  - Dual-list `dataplex.googleapis.com` alongside `bigquery.googleapis.com` and `storage.googleapis.com`.
  - Use Private IP for Composer 3; validate Dataflow jobs (Vertical Autoscaling restrictions) in Dry-Run first.
- **Encryption & Sovereignty:** **KMS Autokey** (automated CMEK with separation of duties), single-tenant Cloud HSM, **Cloud EKM + KAJ + Access Transparency**, Sovereign Controls, Audit Manager, and SCC DSPM / Agent Platform Threat Detection.
- **Break-It `#4a` (Secret Manager Restore Drift):** Restoring a regional Secret Manager backup **drops IAM policies, rotation schedule, `expireTime`, and Pub/Sub topics**, and requires re-selecting CMEK — reconcile via Terraform immediately!
- **GDPR Right to Erasure:** `DELETE` -> expire Iceberg snapshots & WAP tags (eliminate ghost rows) -> **AEAD crypto-shredding** for immutable logs.

<!-- Speaker note: Emphasize checking current VPC-SC creation order and edition constraints before attaching cross-cloud federated connections to an enforced perimeter. -->

---

## Slide 11 — Security Data Lakehouse, `FOCUS` FinOps & Managed DR (`02.3`–`02.4` · Break-It `#4b`)

- **Security Data Lakehouse:** Join BigQuery **Log Analytics** (`_AllLogs`) + **Cloud Asset Inventory** exports + **Google SecOps** (**BYOBQ** `datalake.udm_events` for Standard/Enterprise; **Advanced Linked Export** `secops_linked_datalake.events` `< 5 min` freshness on Enterprise Plus Preview) + `GCP_DLP_CONTEXT`.
- **FinOps Controls:**
  - **Formula #5:** `10 MiB` minimum billed per referenced BigQuery table (`5` tiny tables = `50 MiB` floor!).
  - **BigQuery Editions:** On-Demand (`$6.25/TiB`) vs. Standard (`$0.04`), Enterprise (`$0.06`), Enterprise Plus (`$0.10` / slot-hr, illustrative).
  - **`FOCUS` Export (Preview):** Immutable zero-storage-fee linked dataset (`gcp_billing_export_focus_*`); wrap in views; pair with **FinOps Hub**, CUDs, App Hub, and Pub/Sub budget alerts vs. **spend cap** budgets (50%/80%/100%).
- **Break-It `#4b` (Managed DR Skew):** **Soft failover** drains metadata cleanly (`RPO = 0`); **Hard failover** requires `conditionalFailoverReplicationTime` aligned with GCS Turbo Replication so catalog pointers never jump ahead of replicated Parquet objects.

<!-- Speaker note: Walk through why MIN_BYTES_BILLED is set to 50 MiB across lakehouse_lab: multi-table star joins over tiny fixtures immediately hit the 10 MiB per-table floor. -->

---

## Slide 12 — Module `00`–`02` Lab Checklist & Key Takeaways

1. **Co-locate writable storage, catalog, DLP, and Model Armor in `us-central1`**; keep `US` public warehouses strictly read-only.
2. **Choose `LOGICAL` vs. `PHYSICAL` by formula**, not intuition, and pair Iceberg v3 `.puffin` DVs with automated compaction (`256 MB`) and WAP branch cleanup.
3. **Eliminate direct GCS bucket backdoors**; enforce Credential Vending, IAM Agent Identity (SPIFFE), CAA (`mTLS`+`DPoP`), and PAM JIT.
4. **Test VPC-SC in Dry-Run**, rehearse Secret Manager post-restore Terraform reconciliation, and pass `conditionalFailoverReplicationTime` during hard DR failovers.
5. **Run Next:** Execute `00_setup_and_gcp_lakehouse_compass.ipynb`, complete Labs `01.1`–`02.4`, inspect **Studio Tab 2 (`http://localhost:8092`)**, and verify `teardown_lakehouse.py --dry-run` reports `remaining_active: 0`.

**Next Deck:** [Deck 02 — Medallion, Knowledge Catalog, Lineage & SDP](./02_medallion_governance_lineage_and_sdp_deck.md) · *Copyright 2026 Eri Santos (`Apache-2.0`)*

<!-- Speaker note: Pause for Q&A before moving into the hands-on Labs 01.1 through 02.4. -->
