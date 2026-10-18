# Sub-Module 06.3: Serverless Apache Spark Stored Procedures in BigQuery (CREATE PROCEDURE ... LANGUAGE PYTHON)

> **Theme:** BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** Free Offline Dry-Run (`--dry-run`) / <$0.05 in Live BigQuery

## 💡 Why This Matters

Traditionally, applying AI and machine learning to enterprise warehouse data required exporting terabytes of tables to external GPU clusters. **Sub-Module 06.3: Serverless Apache Spark Stored Procedures in BigQuery (CREATE PROCEDURE ... LANGUAGE PYTHON)** brings generative AI, vector search, and machine learning directly inside BigQuery's petabyte-scale engine—eliminating data movement and keeping governance under standard SQL and Python (`BigFrames`).

## 🎯 Learning Objectives

By completing **Sub-Module 06.3: Serverless Apache Spark Stored Procedures in BigQuery (CREATE PROCEDURE ... LANGUAGE PYTHON)**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Sub-Module 06.3: Serverless Apache Spark Stored Procedures in BigQuery (CREATE PROCEDURE ... LANGUAGE PYTHON)**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Offline Dry-Run Mode (Free — Zero Cloud Account Needed):**
  - Python `3.10+` (`python3 demo.py --dry-run`) to validate SQL syntax and inspect simulated results locally.
- **Live Google Cloud Mode (BigQuery Studio / Colab Enterprise):**
  - A Google Cloud Project with the **BigQuery API**, **BigQuery Connection API**, and **Vertex AI API** enabled.
  - A Cloud Resource Connection (`bq_llm_conn`) and IAM roles: `roles/bigquery.user`, `roles/bigquery.connectionUser`, and `roles/aiplatform.user`.

---

> **Module:** [`06-notebooks-biglake-and-spark-procedures`](../README.md)  
> **Theme Source:** `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames`

---

## 1. Executive Summary

Author and invoke serverless PySpark Stored Procedures directly from BigQuery SQL (`CREATE OR REPLACE PROCEDURE ... LANGUAGE PYTHON`), reading BigQuery tables via `spark.read.format('bigquery')`, performing distributed graph/NLP transformations, and writing results back to BigQuery.

---

## 2. System Architecture & Execution Flow

```mermaid
flowchart LR
    A["BigQuery SQL Caller<br/>CALL bq_ai_workshop.sp_spark_ticket_enrichment('Enterprise')"] --> B["Serverless Spark Connection<br/>WITH CONNECTION us.spark-conn"]
    B --> C["Ephemeral Dataproc Serverless Runtime<br/>OPTIONS(runtime_version='2.2')"]
    C --> D["PySpark Session + spark-bigquery-connector<br/>spark.read.format('bigquery')"]
    D --> E["Output Table Written via Storage Write API<br/>bq_ai_workshop.spark_enriched_tickets"]
```

---

## 3. Technical Deep Dive & Best Practices

### 1. Serverless Apache Spark Procedures Inside BigQuery
When a workload requires custom PySpark libraries, GraphFrames, complex regex/tokenization pipelines, or legacy Spark ETL code, BigQuery lets you encapsulate PySpark directly inside a SQL Stored Procedure:
```sql
CREATE OR REPLACE PROCEDURE `bq_ai_workshop.my_spark_proc`(target_tier STRING)
WITH CONNECTION `us.spark-conn`
OPTIONS (
  engine = 'SPARK',
  runtime_version = '2.2',
  main_file_uri = 'gs://...' -- or inline Python code block!
)
LANGUAGE PYTHON AS R'''
from pyspark.sql import SparkSession
...
''';
```

### 2. Passing SQL Parameters into PySpark
- SQL input parameters declared in `CREATE PROCEDURE(param_name TYPE)` can be read inside the inline Python script via the `bigquery_procedure_params` environment or `sys.argv` / JSON config, allowing seamless SQL-to-Spark orchestration (`CALL bq_ai_workshop.my_spark_proc('Enterprise')`).

### 3. Reading & Writing with the `spark-bigquery-connector`
- Inside the Spark procedure, the `spark-bigquery-connector` is pre-installed and uses the **BigQuery Storage Read & Write APIs** automatically:
  ```python
  df = spark.read.format("bigquery").option("table", "bq_ai_workshop.support_tickets").load()
  df_out.write.format("bigquery").option("table", "bq_ai_workshop.spark_ticket_summary").mode("overwrite").save()
  ```

---

## 4. Hands-On Files in This Sub-Module

| Artifact | Purpose & Execution Mode |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive BigQuery Studio / Colab Enterprise notebook (`%%bigquery` + Python + Exercise & Solution). |
| [`demo.sql`](./demo.sql) | Annotated BigQuery GoogleSQL script for `Serverless Apache Spark Stored Procedures in BigQuery (CREATE PROCEDURE ... LANGUAGE PYTHON)`. |
| [`demo.py`](./demo.py) | Python CLI runner supporting `--dry-run` (offline validation) and `--live --project <PROJECT_ID>`. |
| [`exercise.sql`](./exercise.sql) & [`solution.sql`](./solution.sql) | Guided hands-on lab exercise with `TODO` blocks and complete reference solution. |

### Quick CLI Validation (Offline Dry-Run)
```bash
python3 demo.py --dry-run
```

---

## Official BigQuery Documentation References

| Official Documentation Page | Coverage & Grounding |
| :--- | :--- |
| [Work with Apache Spark Stored Procedures in BigQuery](https://docs.cloud.google.com/bigquery/docs/spark-procedures) | Official BigQuery Documentation (`P1` Theme Grounded) |
| [CREATE PROCEDURE Statement (Apache Spark Engine)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/data-definition-language#create_procedure) | Official BigQuery Documentation (`P1` Theme Grounded) |
| [Create a Spark Connection in BigQuery](https://docs.cloud.google.com/bigquery/docs/connect-to-spark) | Official BigQuery Documentation (`P1` Theme Grounded) |
| [Dataproc Serverless Runtime Versions for Spark Procedures](https://docs.cloud.google.com/dataproc-serverless/docs/concepts/versions/dataproc-serverless-versions) | Official BigQuery Documentation (`P1` Theme Grounded) |
| [Use the Spark BigQuery Connector with Storage API](https://docs.cloud.google.com/dataproc/docs/tutorials/bigquery-connector-spark-example) | Official BigQuery Documentation (`P1` Theme Grounded) |
| [Call Stored Procedures in GoogleSQL (`CALL`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/procedural-language#call) | Official BigQuery Documentation (`P1` Theme Grounded) |
| [BigQuery Docs — Use Spark](https://docs.cloud.google.com/bigquery/docs/use-spark) | Official BigQuery Documentation (`P1` Theme Grounded) |
