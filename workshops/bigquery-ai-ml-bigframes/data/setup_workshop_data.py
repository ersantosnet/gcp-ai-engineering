#!/usr/bin/env python3
"""Hybrid Dataset Generator & BigQuery Seeder for `workshops/bigquery-ai-ml-bigframes/`.

Generates:
1. Local synthetic datasets (`data/synthetic/*.json`) for offline/dry-run validation:
   - `support_tickets.json` (for Module 01 Generative AI & Managed SQL Functions)
   - `product_catalog_docs.json` (for Module 02 Vector Search, Embeddings & RAG)
   - `customer_churn_tabular.json` (for Module 03 BigQuery ML Tabular & Explainability)
   - `daily_demand_timeseries.json` (for Module 04 TimesFM & ARIMA_PLUS Forecasting)
2. `data/seed_bigquery_tables.sql` — Complete GoogleSQL setup script that creates
   the `bq_ai_workshop` schema and materializes workshop tables from both
   `bigquery-public-data` (`thelook_ecommerce`, `bbc_news`, `iowa_liquor_sales`)
   and inline enterprise data.
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta
import json
import math
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = WORKSHOP_ROOT / "data"
SYNTHETIC_DIR = DATA_DIR / "synthetic"
SEED_SQL_PATH = DATA_DIR / "seed_bigquery_tables.sql"


def build_support_tickets() -> list[dict]:
    return [
        {
            "ticket_id": "TCK-1001",
            "customer_tier": "Enterprise",
            "product_area": "BigQuery Vector Search",
            "arr_usd": 185000.0,
            "ticket_text": (
                "Urgent: Our TREE_AH vector index rebuild took 42 minutes after bulk "
                "inserting 1.2M embeddings. We need guidance on STORING columns and "
                "autonomous embedding generation options(asynchronous=TRUE)."
            ),
        },
        {
            "ticket_id": "TCK-1002",
            "customer_tier": "Enterprise",
            "product_area": "BigQuery ML Forecasting",
            "arr_usd": 240000.0,
            "ticket_text": (
                "We are migrating 4,500 retail SKU forecasts from custom Python ARIMA to "
                "AI.FORECAST with TimesFM 2.5 and ARIMA_PLUS_XREG. How do we include "
                "promotional discount regressors and holiday_region='US'?"
            ),
        },
        {
            "ticket_id": "TCK-1003",
            "customer_tier": "Mid-Market",
            "product_area": "BigFrames Python",
            "arr_usd": 64000.0,
            "ticket_text": (
                "Calling df.to_pandas() on our 80GB clickstream table crashed our Colab "
                "notebook kernel with OutOfMemory. Looking for ordering_mode='partial' "
                "and bigframes.ml.cluster.KMeans server-side execution."
            ),
        },
        {
            "ticket_id": "TCK-1004",
            "customer_tier": "Growth",
            "product_area": "Billing & Slot Reservations",
            "arr_usd": 28000.0,
            "ticket_text": (
                "Invoice question: we want to estimate Gemini token costs before running "
                "AI.GENERATE across 500,000 customer reviews. Can AI.COUNT_TOKENS help?"
            ),
        },
        {
            "ticket_id": "TCK-1005",
            "customer_tier": "Enterprise",
            "product_area": "BigLake & Spark",
            "arr_usd": 310000.0,
            "ticket_text": (
                "Critical outage risk: Our nightly PySpark stored procedure reading "
                "BigLake Iceberg tables on Cloud Storage failed with connection permission "
                "errors on the Vertex AI / Spark connection."
            ),
        },
    ]


def build_product_catalog_docs() -> list[dict]:
    return [
        {
            "doc_id": "DOC-BQ-01",
            "category": "Generative AI",
            "title": "Structured Extraction with AI.GENERATE and AI.GENERATE_TABLE",
            "content": (
                "AI.GENERATE evaluates natural language prompts per row using Vertex AI Gemini "
                "endpoints and supports structured outputs via output_schema. AI.GENERATE_TABLE "
                "is a Table-Valued Function (TVF) used in the FROM clause requiring a prompt alias."
            ),
        },
        {
            "doc_id": "DOC-BQ-02",
            "category": "Vector Search",
            "title": "IVF vs TREE_AH Vector Indexes in BigQuery",
            "content": (
                "CREATE VECTOR INDEX accelerates VECTOR_SEARCH using Inverted File (IVF) or "
                "Google ScaNN-based TREE_AH algorithms. Use STORING() to pre-attach payload columns "
                "and lexical_search_columns for hybrid semantic + keyword AI.SEARCH."
            ),
        },
        {
            "doc_id": "DOC-BQ-03",
            "category": "Time Series",
            "title": "Zero-Shot Forecasting with AI.FORECAST (TimesFM 2.5)",
            "content": (
                "AI.FORECAST runs zero-shot time-series forecasting using Google's TimesFM "
                "foundation model directly in SQL without CREATE MODEL training overhead. Pair "
                "with AI.EVALUATE using chronological history_data and actual_data splits."
            ),
        },
        {
            "doc_id": "DOC-BQ-04",
            "category": "BigFrames",
            "title": "Scaling Pandas to Petabytes with bigframes.pandas and bigframes.ml",
            "content": (
                "BigQuery DataFrames (bigframes) compiles pandas and scikit-learn operations "
                "into BigQuery SQL. Enable bpd.options.bigquery.ordering_mode = 'partial' for "
                "high-throughput scans and persist trained models via model.to_gbq()."
            ),
        },
    ]


def build_customer_churn_tabular() -> list[dict]:
    rows = []
    tiers = ["Enterprise", "Mid-Market", "Growth"]
    regions = ["NA", "EMEA", "APAC", "LATAM"]
    for i in range(1, 61):
        tier = tiers[i % len(tiers)]
        region = regions[i % len(regions)]
        monthly_spend = round(1200.0 + (i * 315.5) % 14000.0, 2)
        support_tickets_90d = (i * 3) % 9
        days_since_last_login = (i * 7) % 45
        churned = 1 if (days_since_last_login > 28 and support_tickets_90d >= 5) else 0
        rows.append(
            {
                "customer_id": f"CUST-{1000 + i}",
                "customer_tier": tier,
                "region": region,
                "monthly_spend_usd": monthly_spend,
                "support_tickets_90d": support_tickets_90d,
                "days_since_last_login": days_since_last_login,
                "churned": churned,
            }
        )
    return rows


def build_daily_demand_timeseries() -> list[dict]:
    rows = []
    start = date(2025, 1, 1)
    skus = [("SKU-CLOUD-GPU", 420.0), ("SKU-BQ-SLOTS", 850.0)]
    for day_offset in range(120):
        dt = start + timedelta(days=day_offset)
        for sku_id, base in skus:
            seasonal = 45.0 * math.sin(2.0 * math.pi * (day_offset % 7) / 7.0)
            trend = day_offset * 1.35
            promo_discount = 0.15 if (day_offset % 14 == 0) else 0.0
            promo_lift = 110.0 if promo_discount > 0 else 0.0
            # Inject an anomaly spike on day 95
            anomaly_spike = 320.0 if (day_offset == 95 and sku_id == "SKU-CLOUD-GPU") else 0.0
            demand = round(base + trend + seasonal + promo_lift + anomaly_spike, 2)
            rows.append(
                {
                    "metric_date": dt.isoformat(),
                    "sku_id": sku_id,
                    "promo_discount_pct": promo_discount,
                    "daily_units": demand,
                }
            )
    return rows


SEED_SQL_CONTENT = """-- ============================================================================
-- BigQuery AI, BQML, Vector Search & BigFrames Workshop — Schema & Data Seeder
-- Dataset: `bq_ai_workshop`
-- Grounded in NotebookLM: BigQuery Docs — P1 (12841aa1-4b61-4955-9146-ed32fafadf02)
-- ============================================================================

-- 1. Create the Workshop Dataset (if not exists)
CREATE SCHEMA IF NOT EXISTS `bq_ai_workshop`
OPTIONS (
  location = 'US',
  description = 'Hands-on workshop dataset for BigQuery AI, BQML, Vector Search, and BigFrames'
);

-- 2. Seed Enterprise Support Tickets Table (Used in Modules 01 & 02)
CREATE OR REPLACE TABLE `bq_ai_workshop.support_tickets` AS
SELECT * FROM UNNEST([
  STRUCT(
    'TCK-1001' AS ticket_id, 'Enterprise' AS customer_tier, 'BigQuery Vector Search' AS product_area,
    185000.0 AS arr_usd,
    'Urgent: Our TREE_AH vector index rebuild took 42 minutes after bulk inserting 1.2M embeddings. Need STORING() and autonomous embedding guidance.' AS ticket_text
  ),
  STRUCT(
    'TCK-1002', 'Enterprise', 'BigQuery ML Forecasting', 240000.0,
    'Migrating 4,500 retail SKU forecasts to AI.FORECAST (TimesFM 2.5) and ARIMA_PLUS_XREG with promotional regressors and US holidays.'
  ),
  STRUCT(
    'TCK-1003', 'Mid-Market', 'BigFrames Python', 64000.0,
    'Calling df.to_pandas() on our 80GB clickstream table caused OOM in Colab. Need ordering_mode=partial and bigframes.ml.cluster.KMeans.'
  ),
  STRUCT(
    'TCK-1004', 'Growth', 'Billing & Slot Reservations', 28000.0,
    'We want to estimate Gemini token usage with AI.COUNT_TOKENS before running AI.GENERATE across 500,000 customer reviews.'
  ),
  STRUCT(
    'TCK-1005', 'Enterprise', 'BigLake & Spark', 310000.0,
    'Critical outage risk: Nightly Apache Spark stored procedure reading BigLake Iceberg tables failed with connection IAM error.'
  )
]);

-- 3. Seed E-Commerce Product Catalog View from `bigquery-public-data.thelook_ecommerce`
CREATE OR REPLACE VIEW `bq_ai_workshop.v_ecommerce_products` AS
SELECT
  id AS product_id,
  name AS product_name,
  category,
  brand,
  department,
  ROUND(retail_price, 2) AS retail_price,
  ROUND(cost, 2) AS cost,
  CONCAT(name, ' — Brand: ', IFNULL(brand, 'Generic'), ', Category: ', IFNULL(category, 'General'), ' (', department, ')') AS rich_description
FROM `bigquery-public-data.thelook_ecommerce.products`
WHERE name IS NOT NULL
LIMIT 5000;

-- 4. Seed News Articles View from `bigquery-public-data.bbc_news` (For Embeddings & Vector Search)
CREATE OR REPLACE VIEW `bq_ai_workshop.v_bbc_articles` AS
SELECT
  filename AS article_id,
  category,
  title,
  SUBSTR(body, 1, 1500) AS article_excerpt
FROM `bigquery-public-data.bbc_news.fulltext`
WHERE body IS NOT NULL;

-- 5. Seed Daily Retail Time-Series View from `bigquery-public-data.iowa_liquor_sales`
CREATE OR REPLACE VIEW `bq_ai_workshop.v_daily_category_sales` AS
SELECT
  date AS sale_date,
  category_name,
  ROUND(SUM(sale_dollars), 2) AS total_sales_usd,
  SUM(bottles_sold) AS total_bottles
FROM `bigquery-public-data.iowa_liquor_sales.sales`
WHERE date BETWEEN DATE('2023-01-01') AND DATE('2024-06-30')
  AND category_name IN ('AMERICAN VODKAS', 'CANADIAN WHISKIES', 'STRAIGHT BOURBON WHISKIES', 'BLENDED WHISKIES')
GROUP BY sale_date, category_name;
"""


def generate_all() -> dict[str, Path]:
    SYNTHETIC_DIR.mkdir(parents=True, exist_ok=True)
    files_written: dict[str, Path] = {}

    datasets = {
        "support_tickets.json": build_support_tickets(),
        "product_catalog_docs.json": build_product_catalog_docs(),
        "customer_churn_tabular.json": build_customer_churn_tabular(),
        "daily_demand_timeseries.json": build_daily_demand_timeseries(),
    }
    for filename, payload in datasets.items():
        target = SYNTHETIC_DIR / filename
        target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        files_written[filename] = target

    SEED_SQL_PATH.write_text(SEED_SQL_CONTENT, encoding="utf-8")
    files_written["seed_bigquery_tables.sql"] = SEED_SQL_PATH
    return files_written


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate and verify workshop datasets and BigQuery SQL seed scripts.")
    parser.add_argument("--verify", action="store_true", help="Run integrity assertions on generated datasets.")
    args = parser.parse_args()

    written = generate_all()
    print("[+] Generated Hybrid Workshop Datasets & SQL Seed Script:")
    for name, path in written.items():
        print(f"    - {name} -> {path}")

    if args.verify:
        tickets = json.loads((SYNTHETIC_DIR / "support_tickets.json").read_text())
        docs = json.loads((SYNTHETIC_DIR / "product_catalog_docs.json").read_text())
        churn = json.loads((SYNTHETIC_DIR / "customer_churn_tabular.json").read_text())
        ts = json.loads((SYNTHETIC_DIR / "daily_demand_timeseries.json").read_text())
        sql_text = SEED_SQL_PATH.read_text()

        assert len(tickets) == 5, "Expected 5 support tickets"
        assert len(docs) == 4, "Expected 4 product catalog docs"
        assert len(churn) == 60, "Expected 60 customer churn records"
        assert len(ts) == 240, "Expected 240 daily demand time-series rows"
        assert "CREATE SCHEMA IF NOT EXISTS `bq_ai_workshop`" in sql_text
        print("[✓] Phase 0 Test Plan Passed: All synthetic JSON files and seed_bigquery_tables.sql verified!")


if __name__ == "__main__":
    main()
