# Lesson 06.2 — Vectorized Transforms, `bbq` SQL Pushdowns, Custom Python UDFs, Viz & `dbt`

> **Module:** [`06_bigquery_dataframes_bigframes`](../README.md) · **Industry Vertical:** Telecom Operations (`telecom_churn_events`) & Urban Mobility (`v_citibike_daily_trips`)
> **Runtime Contract:** Google Cloud BigQuery (`US`), `bigframes==2.54.0`, `bigframes.bigquery as bbq`, `@bpd.udf` & `@bpd.remote_function`, Server-Side Plotting (`dpi=100`), `dbt-bigquery` Python Models, `maximum_bytes_billed >= 50 MiB`
> **Companion Hubs:** [Lecture 06](../../lectures/06_bigquery_dataframes_bigframes_python.md) · [ADR 06](../../architectures/06_bigframes_partial_ordering_and_multimodal_adr.md) · [Cheatsheet 05](../../cheatsheets/05_bigframes_bbq_and_blob_accessor_reference.md)

## 💡 Why This Matters

Once teams adopt BigFrames sessions (`06.1`), the next engineering trap is pulling data into Python loops or deploying Cloud Run `@bpd.remote_function` containers for transformations that BigQuery already executes natively in vectorized C++ slots. A regex split or risk-bucket calculation wrapped in a remote HTTP container serializes batches across network hops and adds `10x–30x` latency compared with native `bpd` or `bigframes.bigquery` (`bbq`) SQL pushdowns.

This lesson establishes the **4-tier BigFrames transformation ladder**: (1) built-in vectorized `.str`/`.dt` operators, (2) `bigframes.bigquery` (`bbq`) GoogleSQL pushdowns (`bbq.sql_scalar`, `bbq.struct`, `bbq.date_trunc`, `bbq.array_agg`), (3) managed `@bpd.udf` BigQuery Python UDFs, and (4) `@bpd.remote_function` only for external libraries or network logic—finished with server-side visualizations (`dpi=100`) and production **`dbt` Python models** on BigFrames.

## 🎯 Learning Objectives

1. Chain vectorized `.str` and `.dt` transformations alongside `bigframes.bigquery` (`bbq`) pushdowns (`bbq.sql_scalar`, `bbq.struct`, `bbq.date_trunc`) inside BigQuery slots with zero row downloads.
2. Decide rigorously between native `bbq` SQL pushdowns, managed `@bpd.udf` BigQuery Python UDFs, and Cloud Run-backed `@bpd.remote_function` decorators (`bigquery_connection`, `cloud_function_service_account`, `reuse=True`).
3. Render compact (`dpi=100`) server-side BigFrames visualizations where histogram binning and aggregation execute in BigQuery before transferring tiny bin arrays to Matplotlib.
4. Package BigFrames transformations as scheduled, lineage-tracked **`dbt` Python models** (`submission_method="bigframes"`, `materialized="table"`).

## 🧠 Intuition First

### 1. The 4-Tier BigFrames Execution Ladder (Latency & Serialization Cost)

- **What it does:** Routes each column transformation to the lowest-overhead execution engine capable of expressing it—native SQL pushdown first, BigQuery Python UDF second, and Cloud Run remote HTTP container last.
- **Why you care:** Native vectorized `.str`/`.dt` and `bbq.sql_scalar` run inside BigQuery's columnar Capacitor/Dremel engine at zero serialization overhead ($c_{\text{slot}}$ per row). By contrast, `@bpd.remote_function` adds JSON/Arrow encoding, Cloud Run cold-start/HTTP round-trip latency $L_{\text{rpc}}$ per batch of $B$ rows, and IAM/VPC overhead.
- **Knob to turn:** Inspect `df.sql` after adding a transform; only reach for `@bpd.udf` or `@bpd.remote_function` when third-party PyPI libraries or complex stateful Python cannot be written in GoogleSQL.

$$T_{\text{remote}}(N) = \left\lceil \frac{N}{B} \right\rceil \cdot L_{\text{rpc}} + N \cdot c_{\text{py}} \quad \gg \quad T_{\text{pushdown}}(N) = N \cdot c_{\text{slot}}$$

```python
n_rows, batch_size = 1_000_000, 1_000
rpc_batches = n_rows // batch_size  # 1,000 HTTP batch calls for @remote_function vs. 0 for bbq.sql_scalar
```

### 2. Server-Side Visualization Binning (`df.plot.hist` vs. Raw Scatter)

- **What it does:** Computes histogram bins (`bins=20`) or group aggregates inside BigQuery slots before returning a 20-element summary array to Matplotlib (`dpi=100`).
- **Why you care:** Passing `10,000,000` raw trip durations to `plt.hist()` crashes notebook RAM; pushing binning into BigQuery transfers `< 2 KB` regardless of whether the source table has `100` rows or `100,000,000` rows.
- **Knob to turn:** Pair BigFrames `.groupby()` / `.plot.hist(bins=20)` with `bq_ai_lab.plots.configure_plot_style(dpi=100)` so notebooks remain compact and Cloudtop-headless safe (`matplotlib.use("Agg")`).

```python
raw_points, histogram_bins = 10_000_000, 20
wire_reduction = raw_points / histogram_bins  # 500,000x smaller payload to Matplotlib
```

### Worked Example: Telecom Risk Scoring Across the 4-Tier Ladder

We score subscriber churn risk in `telecom_churn_events` from `dropped_call_rate`, `support_tickets_90d`, and `plan_tier`:

| Tier | BigFrames Construct | Compiled Engine | Best Use Case |
| :--- | :--- | :--- | :--- |
| **Tier 1** | `df["plan_tier"].str.upper()`, `df["primary_tower_id"].str.slice(4, 6)` | BigQuery native SQL | Standard string/datetime/math cleaning |
| **Tier 2** | `bbq.sql_scalar("CASE WHEN {0} >= 0.02 AND {1} >= 3 THEN 'HIGH' ELSE 'NORMAL' END", ...)` | BigQuery native SQL | Custom GoogleSQL expressions, `STRUCT`, `ARRAY_AGG`, `DATE_TRUNC` |
| **Tier 3** | `@bpd.udf(dataset="bq_ai_workshop", packages=["scipy"])` | BigQuery persistent `LANGUAGE python` UDF | Pure-Python / PyPI math without Cloud Run ops |
| **Tier 4** | `@bpd.remote_function(dataset=..., bigquery_connection=..., cloud_function_service_account=...)` | Cloud Run HTTP service | External API enrichment or custom native containers |

- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Vectorized vs. Row-Based Processing (`00/07`)](../../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb) · [Distributed Aggregation & Parallelism (`00/09`)](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb)

## 🏗️ Architecture & Execution Flow

```mermaid
flowchart LR
    subgraph Py["1. BigFrames Python Transforms"]
        T1["Vectorized .str and .dt Operators"]
        T2["bbq.sql_scalar, bbq.struct, bbq.date_trunc"]
        T3["@bpd.udf or @bpd.remote_function for Custom Python"]
    end

    subgraph Engine["2. Warehouse Execution and Visuals"]
        BQ["BigQuery Columnar Slots"]
        VIZ["Server-Side Aggregated Plots dpi=100"]
    end

    subgraph Prod["3. Scheduled Productionization"]
        DBT["dbt-bigquery Python Model - submission_method=bigframes"]
        TBL["Materialized BigQuery Feature Table"]
    end

    T1 --> BQ
    T2 --> BQ
    T3 --> BQ
    BQ --> VIZ
    BQ --> DBT
    DBT --> TBL
```

### Packaging BigFrames Inside a `dbt` Python Model & Live `bbq` Pushdowns

When moving a notebook prototype into scheduled CI/CD, `dbt-bigquery` executes BigFrames directly via `submission_method="bigframes"`:

```python
def model(dbt, session):
    dbt.config(
        materialized="table",
        submission_method="bigframes",
    )
    import bigframes.bigquery as bbq

    df = dbt.ref("telecom_churn_events")
    df["tower_region"] = df["primary_tower_id"].str.slice(4, 6)
    df["risk_band"] = bbq.sql_scalar(
        "CASE WHEN {0} >= 0.02 AND {1} >= 3 THEN 'HIGH' ELSE 'STANDARD' END",
        [df["dropped_call_rate"], df["support_tickets_90d"]],
    )
    return df[["subscriber_id", "tower_region", "plan_tier", "risk_band", "churned"]]
```

In interactive sessions, combine `bbq.date_trunc`, `bbq.struct`, and server-side plotting so Matplotlib receives only compact aggregated series at `dpi=100`:

```python
import bigframes.bigquery as bbq

trips["trip_month"] = bbq.date_trunc(trips["trip_date"], "MONTH")
monthly = trips.groupby(["trip_month", "rider_type"], as_index=False).agg(
    monthly_trips=("trip_count", "sum"),
    avg_trip_minutes=("avg_trip_minutes", "mean"),
)
summary_pdf = monthly.peek(n=10)  # Transfer only compact monthly rollups to Matplotlib
```

## ✅ Self-Check Review & Worked Answers

1. **How does `bbq.sql_scalar` accept column inputs in `bigframes==2.54.0`?** Pass the SQL template string first and a sequence/DataFrame of BigFrames `Series` second (`bbq.sql_scalar("... {0} ... {1} ...", [df["col_a"], df["col_b"]])`).
2. **When should you prefer `@bpd.udf` over `@bpd.remote_function`?** Prefer `@bpd.udf` when you need pure-Python or PyPI math without managing Cloud Run containers; reserve `@bpd.remote_function` (with explicit `cloud_function_service_account`) for external HTTP services or custom container runtimes.
3. **Why do BigFrames visualizations scale to tens of millions of rows?** BigFrames computes histogram bins and group rollups inside BigQuery slots before streaming tiny summary arrays to local Matplotlib (`dpi=100`).

## 💥 Break-It & Production Guardrails

| Failure Mode | Symptom / Failure Mechanism | Production Remediation |
| :--- | :--- | :--- |
| **Wrapping Simple String Math in `@bpd.remote_function`** | Deploys Cloud Run infrastructure and slows queries `10x–30x` for logic GoogleSQL executes natively. | Always attempt vectorized `.str`/`.dt` and `bbq.sql_scalar` first; reserve `@bpd.remote_function` for non-SQL dependencies. |
| **Omitting `cloud_function_service_account` on `@bpd.remote_function`** | `bigframes==2.54.0` requires an explicit `cloud_function_service_account` keyword argument for least-privilege Cloud Run execution. | Always pass a dedicated least-privilege service account (never the default Compute Engine editor account) alongside `bigquery_connection`. |
| **Calling `plt.show()` in Headless Cloudtop CLI Scripts** | Standalone Python scripts hang or fail without an X11 display backend. | Call `bq_ai_lab.plots.configure_plot_style(dpi=100)` (`matplotlib.use("Agg")` outside IPython) and save compact PNGs cleanly. |
| **Using Unparameterized String Interpolation Inside `bbq.sql_scalar`** | Injecting user-controlled strings directly into SQL templates risks SQL injection. | Always pass BigFrames `Series` arguments via positional placeholders (`{0}`, `{1}`) in `bbq.sql_scalar`. |

## 📂 Lesson Files & Execution Runbook

| File | Purpose | Command |
| :--- | :--- | :--- |
| `demo.sql` | GoogleSQL pushdown equivalent of vectorized `str`/`dt`, `bbq.sql_scalar`, `STRUCT`, and `DATE_TRUNC` transforms | Dry-run via `tools/bq_dry_run.py` |
| `demo.py` | Live-first BigFrames CLI (`--print-plan`, `--sql-dry-run`, live vectorized `bpd` + `bbq` transforms + `dbt` model spec + `dpi=100` plot) | `workshops/bigquery-ai-ml-bigframes/.venv/bin/python .../demo.py --print-plan` |
| `demo.ipynb` | 5-badge interactive notebook with `bbq` pushdowns, `@bpd.udf` vs. `@bpd.remote_function` audit, server-side `dpi=100` chart, and `dbt` Python model | Open in Jupyter / Colab / BigQuery Studio |
| `exercise.sql` & `exercise.py` | Guided challenge: engineer telecom `tower_region` + `risk_band` features via `bpd.str` & `bbq.sql_scalar` | Implement TODOs, test `--print-plan` |
| `solution.sql` & `solution.py` | Complete reference solution writing `solution_06_2_telecom_features` and asserting zero-row-download pushdowns | `workshops/bigquery-ai-ml-bigframes/.venv/bin/python .../solution.py --print-plan` |

## 📚 Official BigQuery Documentation References

| Topic | Official Documentation |
| :--- | :--- |
| Data Manipulation in BigFrames | [Manipulate Data with BigQuery DataFrames](https://docs.cloud.google.com/bigquery/docs/dataframes-data-manipulation) |
| Custom Python Functions (`@udf` & `@remote_function`) | [Use Custom Python Functions in BigQuery DataFrames](https://docs.cloud.google.com/bigquery/docs/dataframes-custom-python-functions) |
| Server-Side Visualizations | [Visualize Data with BigQuery DataFrames](https://docs.cloud.google.com/bigquery/docs/dataframes-visualizations) |
| `dbt` Python Models on BigFrames | [Use BigQuery DataFrames with `dbt`](https://docs.cloud.google.com/bigquery/docs/dataframes-dbt) |
| BigFrames Python API Reference | [BigQuery DataFrames API Reference](https://docs.cloud.google.com/bigquery/docs/reference/bigquery-dataframes) |
