# Sub-Module 06.3: Serverless Apache Spark Stored Procedures in BigQuery (CREATE PROCEDURE ... LANGUAGE PYTHON)

> **Module:** [`06-notebooks-biglake-and-spark-procedures`](../README.md)  
> **NotebookLM Source:** `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames` (`12841aa1-4b61-4955-9146-ed32fafadf02`)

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
| [`exercise_and_solution.sql`](./exercise_and_solution.sql) | Guided hands-on lab exercise with `TODO` blocks and complete reference solution. |

### Quick CLI Validation (Offline Dry-Run)
```bash
python3 demo.py --dry-run
```

---

## Official BigQuery Documentation & NotebookLM References

| Official Documentation Page | Coverage & Grounding |
| :--- | :--- |
| [Work with Apache Spark Stored Procedures in BigQuery](https://docs.cloud.google.com/bigquery/docs/spark-procedures) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [CREATE PROCEDURE Statement (Apache Spark Engine)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/data-definition-language#create_procedure) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [Create a Spark Connection in BigQuery](https://docs.cloud.google.com/bigquery/docs/connect-to-spark) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [Dataproc Serverless Runtime Versions for Spark Procedures](https://docs.cloud.google.com/dataproc-serverless/docs/concepts/versions/dataproc-serverless-versions) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [Use the Spark BigQuery Connector with Storage API](https://docs.cloud.google.com/dataproc/docs/tutorials/bigquery-connector-spark-example) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [Call Stored Procedures in GoogleSQL (`CALL`)](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/procedural-language#call) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Use Spark](https://docs.cloud.google.com/bigquery/docs/use-spark) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
