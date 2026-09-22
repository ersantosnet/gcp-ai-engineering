# Sub-Module 06.1: Colab Enterprise Notebooks, %%bigquery Magics & Data Science Agent

> **Module:** [`06-notebooks-biglake-and-spark-procedures`](../README.md)  
> **NotebookLM Source:** `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames` (`12841aa1-4b61-4955-9146-ed32fafadf02`)

---

## 1. Executive Summary

Develop interactive notebooks inside BigQuery Studio using Colab Enterprise runtimes, execute parameterized `%%bigquery` magic cells that bind directly to DataFrames, leverage the Gemini Data Science Agent for automated EDA/feature engineering, and schedule headless notebook executions.

---

## 2. System Architecture & Execution Flow

```mermaid
flowchart LR
    A["BigQuery Studio<br/>Colab Enterprise Notebook"] --> B["%%bigquery df_results --params $params<br/>Parameterized SQL Execution"]
    B --> C["Gemini Data Science Agent<br/>Automated EDA, Plotting & Modeling"]
    C --> D["Notebook Runtime Template<br/>(VPC-SC, Custom Machine & Idle Shutdown)"]
    D --> E["Scheduled Notebook Execution<br/>(BigQuery Pipelines & Workflows)"]
```

---

## 3. Technical Deep Dive & Best Practices

### 1. Colab Enterprise Notebooks in BigQuery Studio
- **Unified Code Asset Management:** Notebooks live alongside Saved Queries, Routines, and DataCanvas inside BigQuery Studio (powered by Dataform repository versioning and IAM access controls).
- **Runtime Templates:** Administrators define Vertex AI Colab Enterprise Runtime Templates specifying machine type (e.g., `e2-highmem-4` or GPU `g2-standard-8`), network/VPC-SC peering, CMEK encryption, and idle auto-shutdown timers.

### 2. `%%bigquery` IPython Magics & Parameter Binding
- **`%%bigquery my_df`:** Executes the cell's GoogleSQL query on BigQuery and stores the result directly into a local Pandas DataFrame (`my_df`) or BigFrames DataFrame.
- **Parameterized Execution (`--params`):**
  ```python
  params = {"min_price": 50.0, "target_category": "Outerwear"}
  ```
  ```sql
  %%bigquery filtered_products --params $params
  SELECT id, name, category, retail_price
  FROM `bq_ai_workshop.v_ecommerce_products`
  WHERE retail_price >= @min_price AND category = @target_category
  ```

### 3. Gemini Data Science Agent & Notebook Scheduling
- **Data Science Agent:** Generates multi-step exploratory data analysis (EDA) plans, cleans missing values, builds plots, and synthesizes BigFrames/BQML training pipelines from natural-language objectives.
- **Scheduled Notebooks:** Any Colab Enterprise notebook can be scheduled directly in BigQuery Studio using cron expressions, executing headlessly on ephemeral managed runtimes and logging output notebook artifacts to Cloud Storage.

---

## 4. Hands-On Files in This Sub-Module

| Artifact | Purpose & Execution Mode |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive BigQuery Studio / Colab Enterprise notebook (`%%bigquery` + Python + Exercise & Solution). |
| [`demo.sql`](./demo.sql) | Annotated BigQuery GoogleSQL script for `Colab Enterprise Notebooks, %%bigquery Magics & Data Science Agent`. |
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
| [Create and Manage Notebooks in BigQuery Studio](https://docs.cloud.google.com/bigquery/docs/create-notebooks) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [Collaborate & Share Notebooks in BigQuery Studio](https://docs.cloud.google.com/bigquery/docs/collaborate-notebooks) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [Manage Notebook Runtime Templates & Idle Shutdown](https://docs.cloud.google.com/bigquery/docs/manage-notebooks) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [Schedule Notebooks in BigQuery Studio Pipelines](https://docs.cloud.google.com/bigquery/docs/orchestrate-notebooks) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [Troubleshoot BigQuery Studio Notebooks & Runtimes](https://docs.cloud.google.com/bigquery/docs/troubleshoot-notebooks) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [Use the Data Science Agent in Colab Enterprise](https://docs.cloud.google.com/bigquery/docs/data-science-agent) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [Generate Code with Gemini in BigQuery Studio](https://docs.cloud.google.com/bigquery/docs/write-sql-gemini) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [Explore Data with BigQuery DataCanvas](https://docs.cloud.google.com/bigquery/docs/datacanvas) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Colab Agent Tutorial](https://docs.cloud.google.com/bigquery/docs/colab-agent-tutorial) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Colab Data Apps](https://docs.cloud.google.com/bigquery/docs/colab-data-apps) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Colab Data Science Agent](https://docs.cloud.google.com/bigquery/docs/colab-data-science-agent) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Explore Data Colab](https://docs.cloud.google.com/bigquery/docs/explore-data-colab) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Notebooks Introduction](https://docs.cloud.google.com/bigquery/docs/notebooks-introduction) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Quickstarts/Notebook Gallery Quickstart](https://docs.cloud.google.com/bigquery/docs/quickstarts/notebook-gallery-quickstart) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
| [BigQuery Docs — Visualize Data Colab](https://docs.cloud.google.com/bigquery/docs/visualize-data-colab) | Official BigQuery Documentation (`P1` NotebookLM Grounded) |
