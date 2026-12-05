# Lesson 07.1 — Colab Enterprise, Data Science Agent & Geospatial Data Apps

**Module:** [Module 07 — Notebooks, Lakehouse Storage, Spark Procedures & GraphRAG Bridges](../README.md)
**Industry Vertical:** Logistics Networks & Geospatial Urban Mobility (`bigquery-public-data.new_york_citibike`, `bq_ai_workshop.logistics_shipments`)
**Runtime Contract:** Google Cloud BigQuery (`US`), BigQuery Studio & Colab Enterprise (`VERTEX_PRODUCT=COLAB_ENTERPRISE` auth guard), `bq_ai_lab` guarded runner (`maximum_bytes_billed >= 50 MiB`)
**Companion Hubs:** [Lecture 07](../../lectures/07_colab_enterprise_biglake_spark_and_graphrag.md) · [ADR 07](../../architectures/07_biglake_spark_procedures_and_graphrag_adr.md) · [Cheatsheet 06](../../cheatsheets/06_finops_quotas_iam_and_vpc_sc_checklist.md) · [Setup Compass](../../00_setup_and_bigquery_ai_compass.ipynb)

## 💡 Why This Matters

Logistics planners and urban mobility analysts need an interactive notebook workspace that scales cleanly from ad-hoc geospatial exploration to scheduled executive reporting without leaking credentials or breaking when moving between laptops, consumer Colab, and enterprise VPCs. Three recurring friction points stall notebook-driven teams in production:

1. **Consumer vs. Enterprise Runtime Auth Collisions:** Calling `google.colab.auth.authenticate_user()` unconditionally fails or disrupts managed identity inside Colab Enterprise, where Vertex AI already injects workspace credentials via Application Default Credentials (ADC).
2. **Unscheduled Notebook Islands:** Analysts build insightful route-delay charts over `new_york_citibike` or `logistics_shipments` inside ad-hoc notebooks that never get orchestrated on reproducible schedules or published as parameterized Colab Data Apps for operations teams.
3. **Geospatial Metric Distortion:** Computing Euclidean distance directly on raw latitude and longitude degrees introduces severe error across latitudes (a degree of longitude shrinks by $\cos(\phi)$ away from the equator), distorting hub catchment zones and urban station clustering unless delegated to BigQuery's spherical `GEOGRAPHY` engine (`ST_GEOGPOINT`, `ST_DISTANCE`, `ST_CLUSTERDBSCAN`).

This lesson pairs reproducible BigQuery `GEOGRAPHY` queries and `COLAB_ENTERPRISE`-guarded Python code with step-by-step console walkthroughs for BigQuery Studio Notebook Scheduling, the Colab Data Science Agent, and Colab Data Apps.

## 🎯 Learning Objectives

By the end of this lesson, you will be able to:

1. Guard notebook authentication cleanly across all five runtimes using `bq_ai_lab.preflight.is_colab_enterprise()` and `maybe_authenticate_colab()` so `authenticate_user()` never runs inside Colab Enterprise.
2. Execute spherical geospatial queries in BigQuery over `new_york_citibike` stations and `logistics_shipments` hubs using `ST_GEOGPOINT`, `ST_DISTANCE`, `ST_DWITHIN`, and `ST_CLUSTERDBSCAN`.
3. Configure scheduled BigQuery Studio notebooks, manage runtime templates, and use the Colab Data Science Agent to accelerate exploratory SQL and Python workflows without bypassing `maximum_bytes_billed` cost guardrails.
4. Design parameterized Colab Data Apps that surface live BigQuery geospatial KPIs to non-technical logistics dispatchers with clear console-UI versus headless-code verification boundaries.

## 🧠 Intuition First

### Spherical Geodesic Distance vs. Flat Degree Approximation

- **What it does:** Projects `(longitude, latitude)` coordinates onto the WGS84 reference ellipsoid/sphere via `ST_GEOGPOINT(lon, lat)` and computes exact great-circle distance in meters with `ST_DISTANCE(g1, g2)` instead of treating degrees as a flat Cartesian grid.
- **Why you care:** At New York City's latitude (`40.7` degrees North), one degree of latitude equals roughly `111.1 km`, whereas one degree of longitude shrinks to `84.3 km` (`111.1 * cos(40.7 deg)`). A naive Euclidean filter misclassifies urban bike stations and freight hubs by more than `24%` along east-west corridors.
- **Knob to turn:** Always store and index spatial coordinates as BigQuery `GEOGRAPHY` (`ST_GEOGPOINT(longitude, latitude)` — note longitude FIRST!), use `ST_DWITHIN(g1, g2, radius_meters)` for index-accelerated radius joins, and tune `epsilon` (meters) plus `min_points` in `ST_CLUSTERDBSCAN` for hub catchment clustering.
- **Formula:**

$$d_{\text{sphere}} = 2 R \arcsin\left(\sqrt{\sin^{2}\left(\frac{\Delta \phi}{2}\right) + \cos(\phi_{1}) \cos(\phi_{2}) \sin^{2}\left(\frac{\Delta \lambda}{2}\right)}\right)$$

- **Python intuition:**

```python
import numpy as np

# Compare 1-degree longitude span at the equator (0 deg) vs. NYC (40.7 deg N)
earth_km_per_deg = 111.32
lon_km_equator = earth_km_per_deg * np.cos(np.deg2rad(0.0))    # 111.32 km
lon_km_nyc = earth_km_per_deg * np.cos(np.deg2rad(40.7))       #  84.39 km (~24.2% shorter)
```

- **Worked example:** Consider two freight hubs separated by `0.5` degrees of longitude near Newark (`HUB-EWR`, `40.6895 N, -74.1745 W`). A flat degree formula estimates `55.66 km`, overstating true great-circle road-corridor radius (`42.20 km`) by `13.46 km`. Calling `ST_DISTANCE(ST_GEOGPOINT(origin_lon, origin_lat), ST_GEOGPOINT(dest_lon, dest_lat))` in BigQuery computes accurate meter-scale distances at warehouse speed with zero client-side coordinate conversion.
- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Exploratory Data Analysis](../../../../learning/01-exploratory-data-analysis/README.md) · [Distributed Aggregation & Parallelism](../../../../learning/00-math-for-ai/09_distributed_aggregation_and_parallelism.ipynb)

## Architecture & Interactive Console-to-Code Workflow

```mermaid
flowchart LR
    subgraph Studio["BigQuery Studio and Colab Enterprise"]
        NB["Colab Enterprise Notebook - Managed Runtime"]
        DSA["Data Science Agent - Guided EDA and SQL Drafting"]
        SCHED["Scheduled Execution - Cron and Parameterized Runs"]
        APP["Colab Data App - Interactive Dispatcher View"]
    end

    subgraph Guard["Runtime Auth and Cost Guardrails"]
        AUTH["maybe_authenticate_colab - Skips COLAB_ENTERPRISE"]
        BQG["bq_ai_lab.sql_runner - 50 MiB Cap and Caller Billing"]
    end

    subgraph Data["BigQuery Spatial Warehouse - US"]
        CITI["bigquery-public-data.new_york_citibike"]
        SHIP["bq_ai_workshop.logistics_shipments"]
        GEO["GEOGRAPHY Engine - ST_GEOGPOINT, ST_DISTANCE, ST_CLUSTERDBSCAN"]
    end

    NB --> AUTH
    DSA --> NB
    SCHED --> NB
    NB --> APP
    AUTH --> BQG
    BQG --> GEO
    CITI --> GEO
    SHIP --> GEO
```

### Non-Interactive Console Walkthroughs vs. Reproducible Code Contracts

BigQuery Studio includes three rich browser UI capabilities—**Notebook Gallery & Scheduling**, the **Colab Data Science Agent**, and **Colab Data Apps**—whose click-driven UI controls cannot be executed headlessly inside CI or batch scripts. To keep your workflow both interactive and engineering-grade, separate console actions from verifiable code contracts:

| Capability | Interactive Console Walkthrough (BigQuery Studio UI) | Reproducible Code & SQL Contract (`demo.py` / `demo.sql`) |
| :--- | :--- | :--- |
| **Colab Enterprise & Gallery** | Open **BigQuery Studio -> Notebooks -> Notebook Gallery**, select a template, attach a Colab Enterprise Runtime Template (VPC + service account), and click **Schedule** to run daily/hourly with GCS output logs. | Verify `is_colab_enterprise()` and `maybe_authenticate_colab()` so the exact same `.ipynb` executes without error across local `uv`, consumer Colab, Colab Enterprise, Workbench, and BigQuery Studio. |
| **Data Science Agent** | Open the **Gemini / Data Science Agent** side panel inside a Colab Enterprise notebook, attach `bq_ai_workshop.logistics_shipments`, and request an end-to-end delay hotspot analysis plan; review generated SQL/Python cells before executing. | Validate every generated SQL query through `validate_sql_guardrails()` and `dry_run_query()` (`USD 0.00` byte estimate) before executing with `maximum_bytes_billed >= 50 MiB`. |
| **Geospatial Visualization** | Render interactive BigQuery `GEOGRAPHY` polygons and station markers using Colab Enterprise geospatial maps (`visualize-data-colab` / `geospatial-visualize-colab`). | Compute deterministic `ST_GEOGPOINT`, `ST_DISTANCE`, and `ST_CLUSTERDBSCAN` metrics in SQL (`demo.sql`) and save compact `dpi=100` Matplotlib summaries (`bq_ai_lab.plots`) for headless verification. |
| **Colab Data Apps** | Add `@param` form controls (`carrier`, `min_transit_hours`), toggle **View -> Colab Data App** mode to hide code cells for logistics stakeholders, and share read-only interactive runs. | Parameterize every BigQuery filter via `@carrier` / `@max_radius_km` query parameters (`ScalarQueryParameter`) so user input never interpolates raw SQL strings. |

## 💥 Break-It & Production Guardrails

| Failure Mode | Anti-Pattern Trigger | Guardrail Catch & Production Fix |
| :--- | :--- | :--- |
| **Colab Enterprise Auth Crash** | Calling `google.colab.auth.authenticate_user()` unconditionally when `"google.colab" in sys.modules` | Colab Enterprise sets `VERTEX_PRODUCT=COLAB_ENTERPRISE` and already provides ADC. Always call `bq_ai_lab.preflight.maybe_authenticate_colab()` instead. |
| **Reversed Lat/Lon Arguments** | Writing `ST_GEOGPOINT(origin_lat, origin_lon)` (`40.68, -74.17`) | BigQuery follows GeoJSON `(longitude, latitude)` order! Latitude `> 90` or `< -90` throws `Invalid geography` immediately. Always pass `ST_GEOGPOINT(lon, lat)`. |
| **Unbilled Public-Project Client** | Creating `bigquery.Client(project="bigquery-public-data")` when exploring `new_york_citibike` | Always pass `build_billing_project_kwargs(cfg)` so queries bill your active project (`cfg.project_id`) under `maximum_bytes_billed >= 50 MiB`. |
| **Unbounded Data Science Agent Queries** | Executing agent-generated SQL directly on multi-terabyte tables without dry-run inspection | Inspect `dry_run_query()` first and attach `QueryJobConfig(maximum_bytes_billed=cfg.max_bytes_billed)` on every notebook cell. |
| **String-Interpolated Data App Filters** | Using f-strings (`f"WHERE carrier = '{user_input}'"`) inside Colab Data App `@param` cells | Use BigQuery parameterized queries (`@carrier`) via `execute_query_guarded(..., params={"carrier": carrier})` to prevent SQL injection. |

### Production Scheduling, Cost Controls & Verification Checklist

Moving a geospatial analysis from an exploratory notebook into a recurring logistics operations artifact requires three operational guardrails:

1. **Isolated Runtime Templates & Service Accounts:** Bind every scheduled BigQuery Studio notebook to a dedicated Colab Enterprise Runtime Template configured with a least-privilege service account (`roles/bigquery.jobUser`, `roles/bigquery.dataViewer` on source datasets, and `roles/bigquery.dataEditor` only on the target reporting dataset). Avoid scheduling notebooks under personal human credentials that break when team members rotate.
2. **Partitioned Output Logs & Idempotent Views:** Direct scheduled execution artifacts to a lifecycle-managed Cloud Storage bucket (`30`-day retention) and write notebook outputs using `CREATE OR REPLACE VIEW` or partition-scoped `MERGE` statements so retries never duplicate daily hub delay metrics.
3. **Byte-Cap Parity Across Interactive and Scheduled Runs:** Set `maximum_bytes_billed >= 50 MiB` inside both interactive Colab Data App callbacks and scheduled runs. When the Data Science Agent drafts exploratory SQL against public or raw logistics tables, run `dry_run_query()` first so accidental cross-joins fail at `USD 0.00` instead of burning on-demand query slots.

Before moving on to Lesson `07.2`, verify these five checkpoints:

- [ ] `demo.py --print-plan` exits `0` offline and prints `is_colab_enterprise()` guard status alongside rendered geospatial SQL.
- [ ] `demo.py --sql-dry-run` returns a valid byte estimate for `USD 0.00` without scanning live data.
- [ ] Live `demo.py` creates `demo_logistics_corridor_geo` and returns positive Haversine distances (`ST_DISTANCE`) and non-null `ST_CLUSTERDBSCAN` cluster labels.
- [ ] Reversed `ST_GEOGPOINT(lat, lon)` inputs (passing `-118.41` as latitude) raise `BadRequest` in the Break-It check, confirming coordinate ordering safety.
- [ ] `solution.py` executes parameterized carrier filtering (`@carrier`) without raw SQL string interpolation.

## 📂 Lesson Files & Execution Runbook

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive five-badge notebook verifying `COLAB_ENTERPRISE` auth guards, live `new_york_citibike` + `logistics_shipments` `GEOGRAPHY` queries, `dpi=100` geospatial delay visual, and Break-It lat/lon check |
| [`demo.sql`](./demo.sql) | End-to-end GoogleSQL geospatial analytics (`demo_` views/tables, `ST_GEOGPOINT`, `ST_DISTANCE`, `ST_DWITHIN`, `ST_CLUSTERDBSCAN`) across Citibike stations and logistics hubs |
| [`demo.py`](./demo.py) | Live-first CLI runner supporting `--print-plan`, `--sql-dry-run`, and guarded live execution with `maybe_authenticate_colab()` audit and `bq_ai_lab.ledger` tracking |
| [`exercise.sql`](./exercise.sql) | Guided geospatial SQL challenge to cluster logistics hubs within `750 km` and compute parameterized carrier delay KPIs |
| [`exercise.py`](./exercise.py) | Student scaffold raising `NotImplementedError` until the geospatial clustering and parameterized Data App query TODOs are implemented |
| [`solution.sql`](./solution.sql) | Complete SQL reference solution (`solution_` prefixed objects so concurrent runs never collide with `demo_`) |
| [`solution.py`](./solution.py) | Complete Python reference solution with live BigQuery assertions and parameterized carrier filtering |

```bash
# 1. Inspect rendered SQL, guardrail checks, and Colab Enterprise auth contract offline
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/07_notebooks_lakehouse_and_graph_bridges/07.1_colab_enterprise_data_science_agent_and_apps/demo.py \
  --print-plan

# 2. Estimate bytes scanned for USD 0.00 via live BigQuery dry-run
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/07_notebooks_lakehouse_and_graph_bridges/07.1_colab_enterprise_data_science_agent_and_apps/demo.py \
  --sql-dry-run

# 3. Execute live against BigQuery with >= 50 MiB byte guardrail
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/07_notebooks_lakehouse_and_graph_bridges/07.1_colab_enterprise_data_science_agent_and_apps/demo.py
```

## 📚 Official BigQuery Documentation References

| Topic | Official Documentation |
| :--- | :--- |
| Create Studio Notebooks | [Create Notebooks in BigQuery Studio](https://docs.cloud.google.com/bigquery/docs/create-notebooks) |
| Manage Notebooks | [Manage BigQuery Studio Notebooks](https://docs.cloud.google.com/bigquery/docs/manage-notebooks) |
| Schedule & Orchestrate Notebooks | [Orchestrate Notebooks on a Schedule](https://docs.cloud.google.com/bigquery/docs/orchestrate-notebooks) |
| Notebook Gallery Quickstart | [BigQuery Notebook Gallery Quickstart](https://docs.cloud.google.com/bigquery/docs/quickstarts/notebook-gallery-quickstart) |
| Explore Data in Colab Enterprise | [Explore Data with Colab Enterprise](https://docs.cloud.google.com/bigquery/docs/explore-data-colab) |
| Visualize Data in Colab | [Visualize BigQuery Data in Colab](https://docs.cloud.google.com/bigquery/docs/visualize-data-colab) |
| Geospatial Visualization | [Visualize Geospatial Data in Colab Enterprise](https://docs.cloud.google.com/bigquery/docs/geospatial-visualize-colab) |
| Data Science Agent Overview | [Use the Colab Enterprise Data Science Agent](https://docs.cloud.google.com/bigquery/docs/colab-data-science-agent) |
| Data Science Agent Tutorial | [Analyze Data with the Colab Data Science Agent Tutorial](https://docs.cloud.google.com/bigquery/docs/colab-agent-tutorial) |
| Colab Data Apps | [Build and Share Colab Data Apps](https://docs.cloud.google.com/bigquery/docs/colab-data-apps) |
