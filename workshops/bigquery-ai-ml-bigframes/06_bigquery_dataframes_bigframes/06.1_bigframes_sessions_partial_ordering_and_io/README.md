# Lesson 06.1 — BigFrames Sessions, Partial Ordering & Lazy Warehouse I/O

> **Module:** [`06_bigquery_dataframes_bigframes`](../README.md) · **Industry Vertical:** Urban Mobility (`bigquery-public-data.new_york_citibike` & `v_citibike_daily_trips`) & Telecom (`telecom_churn_events`)
> **Runtime Contract:** Google Cloud BigQuery (`US`), `bigframes==2.54.0`, **`from bigframes import BigQueryOptions`**, `ordering_mode="partial"`, `repr_mode="deferred"`, `maximum_bytes_billed >= 50 MiB`
> **Companion Hubs:** [Lecture 06](../../lectures/06_bigquery_dataframes_bigframes_python.md) · [ADR 06](../../architectures/06_bigframes_partial_ordering_and_multimodal_adr.md) · [Cheatsheet 05](../../cheatsheets/05_bigframes_bbq_and_blob_accessor_reference.md)

## 💡 Why This Matters

Urban mobility datasets such as `bigquery-public-data.new_york_citibike.citibike_trips` hold tens of millions of trip records across years of station telemetry. Calling `pandas.read_gbq("SELECT * ...")` or `df.to_pandas()` on raw tables downloads gigabytes over the network, inflates Python memory by `3x–5x`, and crashes a standard 16 GB notebook VM before a single aggregation finishes.

**BigQuery DataFrames (`bigframes`)** keeps all data inside BigQuery slots while exposing familiar `pandas` syntax (`bigframes.pandas as bpd`). Every filter, projection, and `groupby` compiles into a lazy GoogleSQL expression tree. Configuring `ordering_mode="partial"` and `repr_mode="deferred"` eliminates hidden global sort shuffles and accidental notebook preview scans.

## 🎯 Learning Objectives

1. Configure a `bigframes==2.54.0` session correctly using top-level **`from bigframes import BigQueryOptions`** (not `bigframes.pandas.BigQueryOptions`), `ordering_mode="partial"`, and `bpd.options.display.repr_mode = "deferred"`.
2. Contrast compiled SQL (`df.sql`) under `ordering_mode="strict"` vs. `ordering_mode="partial"` to observe how partial mode drops global `ROW_NUMBER()` sort windows.
3. Inspect bounded samples safely via `.peek(n=10)` rather than materializing full tables with `.to_pandas()`, and understand BigFrames PyArrow-backed data types (`Int64[pyarrow]`, `string[pyarrow]`, `timestamp[us, tz=UTC][pyarrow]`).
4. Close BigFrames sessions cleanly (`session.close()` / `bpd.close_session()`) to release anonymous temporary tables deterministically.

## 🧠 Intuition First

### 1. Why `ordering_mode="partial"` Eliminates the $O(N \log N)$ Sort Tax

- **What it does:** Standard `pandas` enforces a total row order across every operation. In `ordering_mode="strict"`, BigFrames injects synthetic `ROW_NUMBER() OVER (...)` window sorts into compiled SQL so positional indexing works everywhere. Switching to `ordering_mode="partial"` drops synthetic global ordering until you explicitly call `.sort_values()`.
- **Why you care:** A global sort across $N$ rows requires $O(N \log N)$ comparisons and cross-worker shuffles across BigQuery slots, whereas partitioned scans, predicates, and hash `GROUP BY` aggregations stream in linear $O(N)$ time.
- **Knob to turn:** Initialize every analytical session with `BigQueryOptions(project=cfg.project_id, location=cfg.bq_location, ordering_mode="partial")` and `bpd.options.display.repr_mode = "deferred"`.

$$T_{\text{strict}}(N) = \Theta(N \log N) \quad \text{vs.} \quad T_{\text{partial}}(N) = \Theta(N)$$

```python
import math

n_trips = 50_000_000
partial_ops = n_trips
strict_sort_ops = int(n_trips * math.log2(n_trips))  # ~1.28e9 (~25.6x more comparison work)
print(f"Sort-to-scan factor: {strict_sort_ops / partial_ops:.1f}x")
```

### 2. Warehouse Pushdown Ratio (`.peek(10)` vs. Raw `.to_pandas()`)

- **What it does:** Measures the ratio between raw warehouse rows processed inside BigQuery slots and compact aggregated rows materialized into local client Python RAM.
- **Why you care:** Summarizing `50,000,000` CitiBike trips into `180` daily rider-type aggregates inside BigQuery before calling `.to_pandas()` shrinks network transfer and client memory by more than `250,000x`, turning an OOM crash into a sub-second plot.
- **Knob to turn:** Never call `.to_pandas()` on an unaggregated table—push `.filter()`, `.groupby()`, and `.agg()` into BigQuery first, preview rows with `.peek(n=10)`, and only materialize bounded result sets.

```python
raw_rows, aggregated_rows = 50_000_000, 180
pushdown_ratio = raw_rows / aggregated_rows  # 277,778x reduction before local Python RAM
```

### Worked Example: Comparing `strict` vs. `partial` Compilation on CitiBike Trips

Suppose we compute daily trip volume and average duration across Q1 2017 CitiBike rides (`v_citibike_daily_trips` and `new_york_citibike.citibike_trips`):

| Session Setting | Compiled SQL (`df.sql`) | Client Preview Trigger | Local RAM Footprints |
| :--- | :--- | :--- | :--- |
| `ordering_mode="strict"`, `repr_mode="head"` | Injects ordering column + window sort | Fires query on bare cell display | Moderate; unnecessary slot shuffle |
| `ordering_mode="partial"`, `repr_mode="deferred"` + `.peek(10)` | Clean `SELECT ... WHERE ... GROUP BY ...` | Zero queries until `.peek()` / `.to_pandas()` | `< 1 MB` for 10-row Arrow sample |

- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Vectorized vs. Row-Based Processing (`00/07`)](../../../../learning/00-math-for-ai/07_vectorized_vs_row_based_processing.ipynb) · [Distributed Aggregation & Parallelism (`00/09`)](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb) · [Scale on GCP BigQuery EDA (`01/07`)](../../../../learning/01-exploratory-data-analysis/07_scale_on_gcp_bigquery_eda.ipynb)

## 🏗️ Architecture & Execution Flow

```mermaid
flowchart LR
    subgraph Client["1. Python Client - bigframes 2.54.0"]
        OPT["from bigframes import BigQueryOptions"]
        SESS["bigframes.connect - ordering_mode=partial, repr_mode=deferred"]
        EXPR["Lazy bpd.DataFrame Filter and GroupBy Graph"]
    end

    subgraph Compiler["2. BigFrames Query Optimizer"]
        PRUNE["Column Pruning and Predicate Pushdown"]
        SQL["Inspectable df.sql GoogleSQL"]
    end

    subgraph BQ["3. BigQuery Storage and Slots"]
        SLOTS["BigQuery Distributed Hash Aggregation"]
        ARROW["Storage Read API - Bounded .peek(10) Arrow Stream"]
    end

    OPT --> SESS
    SESS --> EXPR
    EXPR --> PRUNE
    PRUNE --> SQL
    SQL --> SLOTS
    SLOTS --> ARROW
    ARROW --> Client
```

### Empirically Verified `bigframes==2.54.0` Session & I/O Pattern

1. **Exact Import Path (`bigframes==2.54.0`):** `BigQueryOptions` is exported from top-level `bigframes` (`from bigframes import BigQueryOptions`), **not** `bigframes.pandas`. Attempting `bpd.BigQueryOptions` raises `AttributeError`.
2. **Deferred Repr & SQL Audit:** Setting `bpd.options.display.repr_mode = "deferred"` prevents Jupyter notebooks from firing BigQuery jobs merely to display an intermediate variable, while `df.sql` prints the exact compiled GoogleSQL so you can dry-run scan bytes before execution.
3. **PyArrow Dtypes & Zero-Copy Storage Read:** BigFrames represents columns with nullable PyArrow extension dtypes (`Int64[pyarrow]`, `Float64[pyarrow]`, `string[pyarrow]`, `date32[day][pyarrow]`) matching BigQuery's Arrow stream format directly—avoiding silent `int64 -> float64` NaN coercions common in legacy NumPy-backed pandas.
4. **Upstream NumPy `2.5.3` Advisory:** Importing `bigframes==2.54.0` under `numpy==2.5.3` emits three upstream `DeprecationWarning`s inside `bigframes/operations/datetimes.py` (`generic` timedelta unit). Keep your own pipeline code completely warning-free.

```python
import bigframes
import bigframes.pandas as bpd
from bigframes import BigQueryOptions

bpd.options.display.repr_mode = "deferred"
session = bigframes.connect(
    BigQueryOptions(
        project="my-project-id",
        location="US",
        ordering_mode="partial",
    )
)
try:
    trips = session.read_gbq("my-project-id.bq_ai_workshop.v_citibike_daily_trips")
    summary = trips.groupby("rider_type", as_index=False).agg(
        active_days=("trip_date", "count"),
        total_trips=("trip_count", "sum"),
        mean_trip_minutes=("avg_trip_minutes", "mean"),
    )
    print(summary.sql[:300])   # Inspect generated SQL before executing
    print(summary.peek(n=10))  # Bounded Arrow sample (< 1 MB)
finally:
    session.close()
```

## ✅ Self-Check Review & Worked Answers

1. **Where must `BigQueryOptions` be imported from in `bigframes==2.54.0`?** Import it from top-level `bigframes` (`from bigframes import BigQueryOptions`); `bigframes.pandas.BigQueryOptions` does not exist in `2.54.0`.
2. **Why pair `ordering_mode="partial"` with `repr_mode="deferred"`?** Partial mode removes hidden `ROW_NUMBER()` sort windows in generated SQL, and deferred mode stops interactive notebook cells from triggering unrequested scan jobs just to print previews.
3. **Why use `.peek(10)` instead of `.to_pandas()` on raw warehouse tables?** `.peek(10)` fetches at most 10 rows without imposing a global sort, protecting local notebook RAM from OOM crashes on multi-gigabyte tables.

## 💥 Break-It & Production Guardrails

| Failure Mode | Symptom / Failure Mechanism | Production Remediation |
| :--- | :--- | :--- |
| **`from bigframes.pandas import BigQueryOptions`** | Raises `ImportError` / `AttributeError` on `bigframes==2.54.0`. | Always import `from bigframes import BigQueryOptions` and pass it to `bigframes.connect(options)`. |
| **Calling `.to_pandas()` on Unfiltered `citibike_trips`** | Transfers tens of millions of rows into local VM RAM, causing kernel OOM and high egress latency. | Push filters and `groupby().agg()` into BigQuery first; inspect samples with `.peek(n=10)`. |
| **Leaving `ordering_mode="strict"` on Analytical Joins** | Compiled `.sql` carries synthetic global ordering keys that multiply slot usage. | Set `ordering_mode="partial"` in `BigQueryOptions` unless positional `.iloc` slicing is explicitly required. |
| **Forgetting `session.close()` in Long-Running Scripts** | Anonymous session-scoped temp tables linger until BigQuery session TTL expiry. | Always wrap live BigFrames sessions in `try ... finally: session.close()`. |

## 📂 Lesson Files & Execution Runbook

| File | Purpose | Command |
| :--- | :--- | :--- |
| `demo.sql` | Baseline GoogleSQL queries matching BigFrames partial-ordering pushdowns on `v_citibike_daily_trips` and `telecom_churn_events` | Dry-run via `tools/bq_dry_run.py` |
| `demo.py` | Live-first BigFrames `2.54.0` CLI (`--print-plan`, `--sql-dry-run`, live partial-ordering `.sql` + `.peek(10)` execution) | `workshops/bigquery-ai-ml-bigframes/.venv/bin/python .../demo.py --print-plan` |
| `demo.ipynb` | 5-badge interactive notebook inspecting `BigQueryOptions`, `df.sql`, PyArrow dtypes, `.peek(10)`, and Break-It import/OOM guards | Open in Jupyter / Colab / BigQuery Studio |
| `exercise.sql` & `exercise.py` | Guided challenge: build a partial-ordering BigFrames telecom tower health summary using `BigQueryOptions` and `.peek(10)` | Implement TODOs, test `--print-plan` |
| `solution.sql` & `solution.py` | Complete reference solution comparing compiled SQL, verifying `ordering_mode="partial"`, and writing `solution_06_1_tower_summary` | `workshops/bigquery-ai-ml-bigframes/.venv/bin/python .../solution.py --print-plan` |

## 📚 Official BigQuery Documentation References

| Topic | Official Documentation |
| :--- | :--- |
| BigFrames Introduction | [Introduction to BigQuery DataFrames](https://docs.cloud.google.com/bigquery/docs/bigquery-dataframes-introduction) |
| Installing BigFrames | [Install BigQuery DataFrames](https://docs.cloud.google.com/bigquery/docs/install-dataframes) |
| BigFrames Quickstart | [BigQuery DataFrames Quickstart](https://docs.cloud.google.com/bigquery/docs/dataframes-quickstart) |
| Sessions & I/O | [Manage Sessions and I/O in BigQuery DataFrames](https://docs.cloud.google.com/bigquery/docs/dataframes-sessions-io) |
| Performance & Partial Ordering | [Optimize Performance in BigQuery DataFrames](https://docs.cloud.google.com/bigquery/docs/dataframes-performance) |
| Arrow & BigQuery Data Types | [Supported Data Types in BigQuery DataFrames](https://docs.cloud.google.com/bigquery/docs/dataframes-data-types) |
