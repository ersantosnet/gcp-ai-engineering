# Cloud Infrastructure & Open Lakehouse Bootstrap (`workshops/apache-spark-ml/infra/`)

This directory provides **two complementary, idempotent infrastructure workflows** for deploying and seeding the **100% Cloud-Native Google Cloud + Open Source Apache Spark 4.x AI Engineering Workshop**:

1. **Declarative Terraform IaC (`main.tf`, `variables.tf`, `outputs.tf`, `versions.tf`)** — Enterprise infrastructure-as-code blueprint provisioning optional project creation, all 16 Google Cloud APIs, a custom Private Google Access VPC + shuffle firewall + Cloud NAT, Cloud Storage buckets (`uniform_bucket_level_access = true`), a BigLake Apache Iceberg REST Catalog (`CATALOG_TYPE_GCS_BUCKET` with `CREDENTIAL_MODE_VENDED_CREDENTIALS`), BigQuery `spark_ml_workshop` dataset + `spark` connection, and least-privilege IAM.
2. **1-Click Python Lakehouse Bootstrap (`bootstrap_lakehouse.py`, `build_venv_archive.py`, `teardown_lakehouse.py`)** — Automated Step-0 ADC verification, project/API/network/bucket/BigLake/BigQuery setup, multi-snapshot Apache Iceberg v2/v3 & Delta Lake `4.2.0` (`UniForm` + Change Data Feed) table seeding, relocatable `venv-pack` archive packaging, and deterministic resource teardown via `.spark_ml_lab_state.json`.

---

## Architecture Topology

```mermaid
flowchart LR
    subgraph NET["Custom VPC (spark-ml-vpc)"]
        SUB["Subnet spark-ml-us-central1 (10.24.0.0/20, PGA=true)"]
        FW["Internal Shuffle Firewall (TCP/UDP 0-65535, ICMP)"]
        NAT["Cloud Router + Cloud NAT (AUTO_ONLY)"]
    end

    subgraph DATA["Borderless Open Lakehouse & BigQuery"]
        PUB1["gs://lakehouse-public-data (Public Iceberg REST, $0 Storage)"]
        PUB2["gs://biglake-public-nyc-taxi-iceberg (Public Iceberg REST, $0 Storage)"]
        LAKE["gs://my-project-id-lakehouse (BigLake Iceberg REST + Delta UniForm)"]
        STG["gs://my-project-id-spark-staging (Deps + venv-pack Archive)"]
        BQ["BigQuery spark_ml_workshop (US) + spark-lakehouse-conn"]
    end

    subgraph COMP["Managed Service for Apache Spark"]
        S30["Serverless 3.0 ManagedSparkSession & Batches (Spark 4.1.2)"]
        S23["Serverless 2.3 Premium Lightning Engine (Gluten/Velox)"]
        GPU["Serverless L4 GPUs & Ephemeral 3.0-ml-ubuntu24 (--max-idle=30m)"]
    end

    SUB --> S30 & S23 & GPU
    FW --> SUB
    NAT --> SUB
    PUB1 & PUB2 & LAKE & STG & BQ --> S30 & S23 & GPU
```

---

## Option A — Declarative Terraform Deployment

1. Copy the sanitized variable template to a local gitignored `terraform.tfvars`:

   ```bash
   cp workshops/apache-spark-ml/infra/terraform.tfvars.example workshops/apache-spark-ml/infra/terraform.tfvars
   ```

2. Edit `workshops/apache-spark-ml/infra/terraform.tfvars` with your `project_id` (and set `create_project = true`, `folder_id` / `org_id`, and `billing_account` if creating a brand-new project).

3. Initialize, validate, and apply:

   ```bash
   terraform -chdir=workshops/apache-spark-ml/infra init
   terraform -chdir=workshops/apache-spark-ml/infra validate
   terraform -chdir=workshops/apache-spark-ml/infra apply
   ```

4. Seed the multi-snapshot Medallion tables and `venv-pack` archive:

   ```bash
   uv run --directory workshops/apache-spark-ml python infra/bootstrap_lakehouse.py --build-venv
   ```

---

## Option B — 1-Click Automated Python Bootstrap (`bootstrap_lakehouse.py`)

By default, Step 0 uses your active **Application Default Credentials (ADC)** (`gcloud auth application-default login`) without creating service account keys. Dedicated workload service account creation is strictly opt-in via `--create-service-account` (or `create_workload_sa = true` in Terraform).

```bash
# Provision/verify infrastructure, seed multi-snapshot Iceberg & Delta tables, and build venv archive
uv run --directory workshops/apache-spark-ml python infra/bootstrap_lakehouse.py --provision-project --build-venv

# Optional: also create an opt-in spark-workload-sa service account and execute 00_setup notebook
uv run --directory workshops/apache-spark-ml python infra/bootstrap_lakehouse.py \
  --provision-project \
  --create-service-account \
  --build-venv \
  --execute-nb00
```

---

## Deterministic Cost-Control & Cleanup (`teardown_lakehouse.py`)

All ephemeral Spark Connect sessions (`ttl=3600s`), Serverless Spark batches, `3.0-ml-ubuntu24` GCE GPU clusters (`--max-idle=30m`), and Vertex Feature Online Stores are tracked in the process-safe local ledger `workshops/apache-spark-ml/.spark_ml_lab_state.json`.

```bash
# Terminate all active Spark sessions, batches, GCE GPU clusters, and Feature Online Stores
uv run --directory workshops/apache-spark-ml python infra/teardown_lakehouse.py

# Full cleanup including seeded writable project_lakehouse tables
uv run --directory workshops/apache-spark-ml python infra/teardown_lakehouse.py --include-lakehouse-tables
```

---

## Official Documentation References

- [Managed Service for Apache Spark Overview](https://docs.cloud.google.com/managed-spark/docs/overview)
- [BigLake Iceberg REST Catalog & Open Lakehouse](https://docs.cloud.google.com/lakehouse/docs/public-datasets)
- [Terraform `google_biglake_iceberg_catalog` Resource](https://registry.terraform.io/providers/hashicorp/google/latest/docs/resources/biglake_iceberg_catalog)
- [Terraform `google_bigquery_connection` Resource](https://registry.terraform.io/providers/hashicorp/google/latest/docs/resources/bigquery_connection)
