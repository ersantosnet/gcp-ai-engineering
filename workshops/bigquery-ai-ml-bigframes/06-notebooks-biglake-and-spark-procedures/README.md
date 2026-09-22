# Module 06: Colab Enterprise Notebooks, BigLake & Apache Spark Procedures (`06-notebooks-biglake-and-spark-procedures`)

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Traditionally, applying AI and machine learning to enterprise warehouse data required exporting terabytes of tables to external GPU clusters. **Module 06: Colab Enterprise Notebooks, BigLake & Apache Spark Procedures (`06-notebooks-biglake-and-spark-procedures`)** brings generative AI, vector search, and machine learning directly inside BigQuery's petabyte-scale engine—eliminating data movement and keeping governance under standard SQL and Python (`BigFrames`).

## 🎯 Learning Objectives

By completing **Module 06: Colab Enterprise Notebooks, BigLake & Apache Spark Procedures (`06-notebooks-biglake-and-spark-procedures`)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Module 06: Colab Enterprise Notebooks, BigLake & Apache Spark Procedures (`06-notebooks-biglake-and-spark-procedures`)**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to validate SQL syntax and inspect simulated results locally.
- **Live Google Cloud Mode (BigQuery Studio / Colab Enterprise):**
  - A Google Cloud Project with the **BigQuery API**, **BigQuery Connection API**, and **Vertex AI API** enabled.
  - A Cloud Resource Connection (`bq_llm_conn`) and IAM roles: `roles/bigquery.user`, `roles/bigquery.connectionUser`, and `roles/aiplatform.user`.

---

## Module Overview & Architecture

Enterprise AI and analytics pipelines rarely consist of standalone SQL queries alone. Production workflows orchestrate **Colab Enterprise notebooks** inside BigQuery Studio, govern open-format lakehouse storage with **BigLake & Apache Iceberg**, stream high-throughput predictions over the **BigQuery Storage Read/Write APIs**, and invoke serverless **Apache Spark stored procedures (`CREATE PROCEDURE ... LANGUAGE PYTHON`)** directly from GoogleSQL.

```mermaid
flowchart LR
    subgraph Studio["BigQuery Studio & Colab Enterprise"]
        NB["Colab Enterprise Notebook<br/>(%%bigquery + Data Science Agent)"]
        SCHED["Scheduled Notebook Pipeline<br/>(Airflow / Cloud Workflows)"]
    end

    subgraph Lakehouse["BigLake & High-Speed I/O"]
        BL["BigLake & Apache Iceberg Tables<br/>(Row/Column Security over GCS)"]
        SAPI["BigQuery Storage Read / Write API<br/>(Apache Arrow / Avro gRPC Streams)"]
    end

    subgraph SparkProc["Serverless Apache Spark in BigQuery"]
        PROC["CREATE PROCEDURE ... LANGUAGE PYTHON<br/>OPTIONS(runtime_version='2.2')"]
        PYSPARK["PySpark Session<br/>(spark-bigquery-connector)"]
    end

    NB --> BL
    BL --> SAPI
    SAPI --> PROC
    PROC --> PYSPARK
```

---

## Sub-Modules in Module 06

| Sub-Module | Directory | Focus Area | Primary Docs Count |
| :--- | :--- | :--- | :---: |
| **06.1** | [`01_colab_enterprise_notebooks_and_data_science_agent/`](./01_colab_enterprise_notebooks_and_data_science_agent/) | Colab Enterprise Notebooks in BigQuery Studio, `%%bigquery` magics, Data Science Agent & scheduling | 10 URLs |
| **06.2** | [`02_biglake_tables_storage_api_and_data_transfers/`](./02_biglake_tables_storage_api_and_data_transfers/) | BigLake managed/external tables, Apache Iceberg, Storage Read/Write Arrow API & Data Transfers | 8 URLs |
| **06.3** | [`03_apache_spark_stored_procedures_in_bigquery/`](./03_apache_spark_stored_procedures_in_bigquery/) | Creating and calling Apache Spark Stored Procedures (`CREATE PROCEDURE ... LANGUAGE PYTHON`) in BigQuery | 6 URLs |
