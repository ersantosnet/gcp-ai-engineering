# Module 06: Colab Enterprise Notebooks, BigLake & Apache Spark Procedures (`06-notebooks-biglake-and-spark-procedures`)

> **NotebookLM Grounding Source:** `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames` (`12841aa1-4b61-4955-9146-ed32fafadf02`) — **24 URLs mapped**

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
