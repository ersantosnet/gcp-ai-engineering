# Cheatsheet 09 — Lakehouse Architecture Discovery & Decision Canvas (1-Page Sheet)

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) · **License:** Apache-2.0 (`Copyright 2026 Eri Santos`)
**Navigation:** [Cheatsheets Index](./README.md) | [Workshop README](../README.md) | [Blueprint 00](../architectures/00_gold_standard_workshop_blueprint.md) | [Instructor Guide](../INSTRUCTOR_GUIDE.md)

Print or copy this single-page worksheet for live customer architecture discovery, design reviews, and capstone planning. Fill every cell before writing Terraform.

## Engagement Header

| Field | Customer Value | Field | Customer Value |
| :--- | :--- | :--- | :--- |
| **Organization / Domain** | `______________________________` | **Target Go-Live & Track** | `____-__-__  [ ] MVP  [ ] Prod` |
| **Primary Data Volume / Growth** | `_____ TB now · _____ % / yr` | **Regulatory Frameworks** | `[ ] GDPR  [ ] HIPAA  [ ] PCI  [ ] SOC2  [ ] Sovereign` |
| **Writable Primary Region** | `[ ] us-central1  [ ] europe-west4  [ ] Other: _______` | **DR Secondary Region / RPO** | `Region: __________ · RPO: ____ min · RTO: ____ min` |
| **Dual-Location Split Rule** | Writable plane (`biglake.{region}.rep.googleapis.com`) strictly separated from read-only multi-region (`US` / `EU`) public datasets | **Model Routing** | Text/Embed: `global` (`gemini-3.8-flash` / `gemini-4-argon` / `gemini-embedding-2`) · Live: regional (`gemini-3.8-live`) |

## Seven-Dimension Architecture Decision Grid

| # | Dimension | Architecture Options (Check Primary Selection) | Sizing Inputs, Guardrails & Key Decision Notes |
| :---: | :--- | :--- | :--- |
| **1** | **Storage & Format Physics** | `[ ] BigQuery Native` `[ ] BQ Managed Iceberg` `[ ] Iceberg REST (P.C.N.T)` `[ ] Delta 4.0 UniForm` `[ ] Object Tables` · GCS: `[ ] HNS` `[ ] Managed Folders` `[ ] Rapid Cache` `[ ] Autoclass` `[ ] WORM Lock` · BQ Billing: `[ ] LOGICAL` `[ ] PHYSICAL` | Compression ratio: `___x` · Time Travel ratio: `___` · Break-even `> 2*(1+TT+FS)` · Iceberg mode: `[ ] CoW` `[ ] v2 MoR` `[ ] v3 .puffin DV` · Target file size: `256 MB` · Auto-GC: `5d` (expire WAP tags/branches) |
| **2** | **Identity, Zero-Trust & FinOps** | Hierarchy: `[ ] Compute/Storage Split` `[ ] Shared VPC` `[ ] PSC` `[ ] SWP` · Tenancy: `[ ] Silo` `[ ] Pool` `[ ] Bridge` · IAM: `[ ] Allow/Deny` `[ ] UAP` `[ ] Agent Identity (SPIFFE)` `[ ] CAA (mTLS+DPoP)` `[ ] IAP` `[ ] Credential Vending` `[ ] PAM JIT` · Crypto: `[ ] CMEK Autokey` `[ ] HSM` `[ ] EKM+KAJ` | VPC-SC: `[ ] Dry-Run` `[ ] Enforced` (dual-list `dataplex`+`bigquery`+`storage`) · Revoke direct bucket `objectViewer` backdoors · Secret Manager restore-drift runbook · SecOps: `[ ] Log Analytics` `[ ] BYOBQ` `[ ] Linked Export` · BQ Compute: `[ ] On-Demand` `[ ] Standard` `[ ] Enterprise` `[ ] Ent Plus` · `FOCUS` export + `[ ] Alerts` `[ ] Spend Cap` |
| **3** | **Medallion & Data Sharing** | Pattern: `[ ] Pure Physical` `[ ] Zero-Copy CoW (CLONE/WAP)` `[ ] Pure Logical` `[ ] Hybrid (Default)` · Model: `[ ] Star` `[ ] OBT` `[ ] Data Vault` `[ ] RANGE SCD2` · Sharing: `[ ] Analytics Hub` `[ ] Delta Sharing` `[ ] DP Clean Room` `[ ] Confidential Space` | Bronze TB: `____` · Daily churn: `___%` · Retention: `___d` · Target amplification: `____x` · Authorized Dataset (avoid `2,500`-ACL view cap) · Certified `DataProducts` (`<= 50` assets, `3` AccessGroups) · `changeRequests` (`<= 250` ops, `90d` TTL) · DP `(epsilon, delta)`: `(___, ___)` |
| **4** | **Governance, Quality & Lineage** | `[ ] Auto Discovery` `[ ] Glossaries (Sheets sync)` `[ ] Managed Connectivity` `[ ] AI Data Insights` `[ ] schema-join` `[ ] Metadata Change Feeds` `[ ] Profiling` `[ ] GraphProfile (<=140/d)` `[ ] Auto-DQ YAML` `[ ] OpenLineage` `[ ] 3 Remote MCPs` | Fail-closed `INFORMATION_SCHEMA` FQN guard enabled? `[ ] Yes` · SDP Discovery: `[ ] BQ` `[ ] GCS` `[ ] Agent Platform` `[ ] S3 (<=30 GB)` · `DataPolicy` v2 masking + `taxonomies:import` IAM sync script for multi-location tags |
| **5** | **Multi-Engine, Streaming & Serving** | Batch/ETL: `[ ] BigQuery SQL` `[ ] Managed Spark + Lightning` `[ ] Cloud Run micro-ETL` `[ ] Flink` `[ ] Trino` · Stream/CDC: `[ ] Pub/Sub->Iceberg+SMTs` `[ ] Managed Kafka` `[ ] Dataflow Beam YAML` `[ ] Datastream (Merge / blmtConfig)` `[ ] Zero-ETL EXTERNAL_QUERY` | Peak stream rate: `____ MB/s` · Beam YAML `autosharding=false` + `bucket(id, 64)` · Kafka `< 10 MiB` `AppendRows` check · Serving: `[ ] MVs` `[ ] Cross-Cloud MV Replicas` `[ ] BI Engine (___ GiB)` `[ ] GEOGRAPHY` `[ ] JSON SEARCH INDEX` |
| **6** | **Orchestration, Borderless & Migration** | Orchestration: `[ ] Dataform 3.0` `[ ] BQ Native Pipelines` `[ ] Orchestration Pipelines YAML` `[ ] Composer 3 (AF 2.11 / 3.x)` `[ ] Eventarc+Workflows` · CI/CD: `[ ] Keyless WIF` `[ ] SLSA L3 / BinAuth (containers)` · Borderless: `[ ] Cross-Cloud Conn (GA)` `[ ] Federated Catalog` `[ ] MV Replicas` `[ ] Pub/Sub Import` `[ ] CCI` | Dataform `dependOnDependencyAssertions: true` · Eventarc prefix filter + idempotency key · Sources: `[ ] AWS Glue` `[ ] Databricks` `[ ] Snowflake` `[ ] Fabric` `[ ] SAP BDC (identifier-field-ids)` `[ ] Workday` `[ ] Salesforce` · Monthly scan: `___ TB` · Cache hit: `___%` · Decision: `[ ] FEDERATE` `[ ] REPLICATE` · Migration: `[ ] SQL Translator` `[ ] ICEBERG_CDC` `[ ] DELTA_LAKE_CDC (stage GCS)` `[ ] STS` `[ ] Hive Endpoint` `[ ] DTS` |
| **7** | **Semantics, AI, AgentOps & AIOps** | Semantic: `[ ] LookML` `[ ] dbt MetricFlow` `[ ] Context Sets (lookupContext)` · BI: `[ ] Conversational Analytics` `[ ] Looker Agentic Workflows` `[ ] Gemini Enterprise Federated` `[ ] BigFrames / Sheets` · AI Ops: `[ ] Snapshot MLOps` `[ ] GCS FUSE+Cache` `[ ] FeatureOnlineStore` `[ ] ADK 2.15 Workflow` `[ ] Agent Registry` | **Safety Gate:** Cloud DLP v2 strictly BEFORE Regional Model Armor (`modelarmor.{region}.rep.googleapis.com`; floor settings untouched)? `[ ] Yes` · Hosted MCPs + `roles/mcp.toolUser` + Skill scan `ENABLED_BLOCKING` · AIOps: `[ ] Cloud Assist` `[ ] _AllLogs SQL` `[ ] Auto-DQ -> WAP Rollback` |

## Go / No-Go Readiness Gates & Cutover Sign-Off

| Gate | Mandatory Pre-Production Verification | Status | Owner |
| :--- | :--- | :---: | :--- |
| **G1. Location & Cost Floor** | Writable resources co-located in single region; `maximum_bytes_billed >= 50 MiB` (`10 MiB`/table floor); `x-goog-user-project` enforced; budgets + Pub/Sub breaker active. | `[ ] Pass` | `____________` |
| **G2. Zero-Trust & Privacy** | Zero static SA keys; `UBLA=true` + enforced `PAP`; no direct bucket `objectViewer` bypass; VPC-SC Dry-Run clean; GDPR snapshot expiry + Secret Manager restore drill complete. | `[ ] Pass` | `____________` |
| **G3. DR & Parity Cutover** | Managed DR soft failover tested; hard failover uses `conditionalFailoverReplicationTime`; migration 3-layer parity (count, aggregates, `FARM_FINGERPRINT` hash) signed off. | `[ ] Pass` | `____________` |
| **G4. AI Safety & Governance** | DLP-before-Model-Armor verified with live PII + injection test; `INFORMATION_SCHEMA` FQN guard active; Context Set golden-query eval meets target accuracy; ledger teardown verified. | `[ ] Pass` | `____________` |

**Top 3 Architecture Risks & Mitigations:** (1) `__________________________________` · (2) `__________________________________` · (3) `__________________________________`
**Architecture Sign-Off:** Data Architect `______________` · Security/IAM `______________` · FinOps `______________` · Date `____-__-__`

*Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/) — Apache-2.0.*
