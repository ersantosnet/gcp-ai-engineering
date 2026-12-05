# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Three-tier multi-industry dataset registry and caller-project billing helpers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from bq_ai_lab.config import BqAiConfig, is_placeholder_project

PUBLIC_BILLING_FORBIDDEN_PROJECTS: frozenset[str] = frozenset(
    {
        "bigquery-public-data",
        "cloud-samples-data",
    }
)


@dataclass(frozen=True, slots=True)
class DatasetSpec:
    """Descriptor for a public BigQuery, public GCS, or workshop dataset resource."""

    key: str
    vertical: str
    tier: Literal["public_bq", "public_gcs", "workshop_bq", "workshop_gcs"]
    fqn: str
    description: str
    modules: tuple[str, ...]
    location: str = "US"


# Tier 1: Zero-copy public BigQuery datasets (always billed to caller's project_id)
PUBLIC_DATASETS: dict[str, DatasetSpec] = {
    "thelook_ecommerce": DatasetSpec(
        key="thelook_ecommerce",
        vertical="retail",
        tier="public_bq",
        fqn="bigquery-public-data.thelook_ecommerce.products",
        description="Global retail e-commerce products, orders, users, and events.",
        modules=("01", "04", "06", "09"),
        location="US",
    ),
    "bbc_news": DatasetSpec(
        key="bbc_news",
        vertical="capital_markets",
        tier="public_bq",
        fqn="bigquery-public-data.bbc_news.fulltext",
        description="Full-text multi-category news corpus for embeddings, vector search, and RAG.",
        modules=("03", "09"),
        location="US",
    ),
    "iowa_liquor_sales": DatasetSpec(
        key="iowa_liquor_sales",
        vertical="supply_chain",
        tier="public_bq",
        fqn="bigquery-public-data.iowa_liquor_sales.sales",
        description="Multi-year retail demand time series for TimesFM, ARIMA_PLUS_XREG, and anomaly detection.",
        modules=("05",),
        location="US",
    ),
    "new_york_citibike": DatasetSpec(
        key="new_york_citibike",
        vertical="mobility",
        tier="public_bq",
        fqn="bigquery-public-data.new_york_citibike.citibike_trips",
        description="Urban bike-share trips for BigFrames partial ordering and large-scale Python analytics.",
        modules=("06",),
        location="US",
    ),
}

# Tier 2: Verified public GCS multimodal sample corpora
PUBLIC_GCS_CORPORA: dict[str, str] = {
    "cymbal_pets_images": "gs://cloud-samples-data/bigquery/tutorials/cymbal-pets/images/",
    "docai_sample_documents": "gs://cloud-samples-data/documentai/SampleDocuments/",
    "docai_bank_statement_pdf": (
        "gs://cloud-samples-data/documentai/SampleDocuments/"
        "BANK_STATEMENT_PROCESSOR/lending_bankstatement.pdf"
    ),
}

# Tier 3: Writable workshop tables and views seeded in `bq_ai_workshop` across all 9 verticals
WORKSHOP_TABLES: dict[str, DatasetSpec] = {
    "retail_multilingual_reviews": DatasetSpec(
        key="retail_multilingual_reviews",
        vertical="retail",
        tier="workshop_bq",
        fqn="bq_ai_workshop.retail_multilingual_reviews",
        description="Multilingual e-commerce product reviews for AI.GENERATE, AI.TRANSLATE, and AI.AGG.",
        modules=("01",),
    ),
    "v_ecommerce_products": DatasetSpec(
        key="v_ecommerce_products",
        vertical="retail",
        tier="workshop_bq",
        fqn="bq_ai_workshop.v_ecommerce_products",
        description="Curated view over bigquery-public-data.thelook_ecommerce.products.",
        modules=("01", "03", "09"),
    ),
    "support_tickets": DatasetSpec(
        key="support_tickets",
        vertical="retail",
        tier="workshop_bq",
        fqn="bq_ai_workshop.support_tickets",
        description="Enterprise support tickets for managed AI SQL operators and FinOps distillation.",
        modules=("01", "02"),
    ),
    "insurance_claims_metadata": DatasetSpec(
        key="insurance_claims_metadata",
        vertical="insurance",
        tier="workshop_bq",
        fqn="bq_ai_workshop.insurance_claims_metadata",
        description="Structured insurance claim metadata table referencing multimodal GCS assets.",
        modules=("02",),
    ),
    "insurance_claims_objects": DatasetSpec(
        key="insurance_claims_objects",
        vertical="insurance",
        tier="workshop_bq",
        fqn="bq_ai_workshop.insurance_claims_objects",
        description="ObjectRef multimodal table linking PDF claims, damage photos, and call audio.",
        modules=("02",),
    ),
    "v_multimodal_asset_refs": DatasetSpec(
        key="v_multimodal_asset_refs",
        vertical="insurance",
        tier="workshop_bq",
        fqn="bq_ai_workshop.v_multimodal_asset_refs",
        description="Unified ObjectRef catalog view across claims, SEC filings, and tower inspection assets.",
        modules=("02", "06"),
    ),
    "capital_markets_filings": DatasetSpec(
        key="capital_markets_filings",
        vertical="capital_markets",
        tier="workshop_bq",
        fqn="bq_ai_workshop.capital_markets_filings",
        description="Capital markets and equity research Form 10-K corpus for embeddings, hybrid search, and AI.RANK.",
        modules=("03", "09"),
    ),
    "sec_filings_parsed": DatasetSpec(
        key="sec_filings_parsed",
        vertical="capital_markets",
        tier="workshop_bq",
        fqn="bq_ai_workshop.sec_filings_parsed",
        description="Parsed SEC 10-K filings (raw-docai) and semantic chunks for multimodal PDF RAG.",
        modules=("02", "03", "09"),
    ),
    "v_bbc_articles": DatasetSpec(
        key="v_bbc_articles",
        vertical="capital_markets",
        tier="workshop_bq",
        fqn="bq_ai_workshop.v_bbc_articles",
        description="Curated view over bigquery-public-data.bbc_news.fulltext for embeddings and AI.RANK.",
        modules=("03",),
    ),
    "fintech_credit_applications": DatasetSpec(
        key="fintech_credit_applications",
        vertical="fintech",
        tier="workshop_bq",
        fqn="bq_ai_workshop.fintech_credit_applications",
        description="Credit underwriting cohort for BQML TRANSFORM, XGBoost, TabFM 1.1, and XAI.",
        modules=("04", "08"),
    ),
    "healthcare_readmissions": DatasetSpec(
        key="healthcare_readmissions",
        vertical="healthcare",
        tier="workshop_bq",
        fqn="bq_ai_workshop.healthcare_readmissions",
        description="Synthetic hospital readmission features for classification, HPT, and TabFM benchmarks.",
        modules=("04",),
    ),
    "media_user_ratings": DatasetSpec(
        key="media_user_ratings",
        vertical="media",
        tier="workshop_bq",
        fqn="bq_ai_workshop.media_user_ratings",
        description="Implicit/explicit media engagement matrix for BQML matrix factorization and clustering.",
        modules=("04",),
    ),
    "v_daily_category_sales": DatasetSpec(
        key="v_daily_category_sales",
        vertical="supply_chain",
        tier="workshop_bq",
        fqn="bq_ai_workshop.v_daily_category_sales",
        description="Daily category revenue/unit series derived from iowa_liquor_sales.",
        modules=("05",),
    ),
    "energy_iot_grid_telemetry": DatasetSpec(
        key="energy_iot_grid_telemetry",
        vertical="energy",
        tier="workshop_bq",
        fqn="bq_ai_workshop.energy_iot_grid_telemetry",
        description="Multivariate energy grid load, solar generation, and weather telemetry for TimesFM 3.0.",
        modules=("05",),
    ),
    "telecom_churn_events": DatasetSpec(
        key="telecom_churn_events",
        vertical="telecom",
        tier="workshop_bq",
        fqn="bq_ai_workshop.telecom_churn_events",
        description="Subscriber usage and tower inspection events for BigFrames ML and multimodal AI.",
        modules=("06",),
    ),
    "v_citibike_daily_trips": DatasetSpec(
        key="v_citibike_daily_trips",
        vertical="mobility",
        tier="workshop_bq",
        fqn="bq_ai_workshop.v_citibike_daily_trips",
        description="Daily urban mobility trip summary view over bigquery-public-data.new_york_citibike.citibike_trips.",
        modules=("06",),
    ),
    "logistics_shipments": DatasetSpec(
        key="logistics_shipments",
        vertical="logistics",
        tier="workshop_bq",
        fqn="bq_ai_workshop.logistics_shipments",
        description="Geospatial route and supplier shipment ledger for BigLake Spark and GraphRAG bridges.",
        modules=("07",),
    ),
    "banking_customer_narratives_pii": DatasetSpec(
        key="banking_customer_narratives_pii",
        vertical="banking",
        tier="workshop_bq",
        fqn="bq_ai_workshop.banking_customer_narratives_pii",
        description="Synthetic regulated-banking narratives (RFC 2606 example.com emails & 555 phones) for DLP + Model Armor.",
        modules=("08", "09"),
    ),
    "agent_events": DatasetSpec(
        key="agent_events",
        vertical="capstone",
        tier="workshop_bq",
        fqn="bq_ai_workshop.agent_events",
        description="BigQuery Agent Analytics event log populated by ADK 2.x capstone runs.",
        modules=("09",),
    ),
}

_VERTICAL_DEFAULT_KEYS: dict[str, str] = {
    "retail": "thelook_ecommerce",
    "ecommerce": "thelook_ecommerce",
    "insurance": "insurance_claims_objects",
    "capital_markets": "bbc_news",
    "finance": "sec_filings_parsed",
    "fintech": "fintech_credit_applications",
    "healthcare": "healthcare_readmissions",
    "media": "media_user_ratings",
    "supply_chain": "iowa_liquor_sales",
    "energy": "energy_iot_grid_telemetry",
    "telecom": "telecom_churn_events",
    "mobility": "new_york_citibike",
    "logistics": "logistics_shipments",
    "banking": "banking_customer_narratives_pii",
    "capstone": "agent_events",
}

_MODULE_DEFAULT_KEYS: dict[str, str] = {
    "01": "thelook_ecommerce",
    "02": "insurance_claims_objects",
    "03": "bbc_news",
    "04": "fintech_credit_applications",
    "05": "iowa_liquor_sales",
    "06": "new_york_citibike",
    "07": "logistics_shipments",
    "08": "banking_customer_narratives_pii",
    "09": "agent_events",
}


def resolve_dataset_spec(vertical_or_lesson: str) -> DatasetSpec:
    """Resolve a `DatasetSpec` by exact dataset/table key, vertical slug, or module/lesson ID."""
    cleaned = (vertical_or_lesson or "").strip().lower()
    if not cleaned:
        raise KeyError("Dataset key, vertical, or lesson identifier must be non-empty.")

    if cleaned in PUBLIC_DATASETS:
        return PUBLIC_DATASETS[cleaned]
    if cleaned in WORKSHOP_TABLES:
        return WORKSHOP_TABLES[cleaned]

    normalized = cleaned.replace("-", "_").replace(" ", "_")
    if normalized in _VERTICAL_DEFAULT_KEYS:
        target = _VERTICAL_DEFAULT_KEYS[normalized]
        return PUBLIC_DATASETS.get(target) or WORKSHOP_TABLES[target]

    # Match lesson or module prefixes such as "01", "01.2", "04_bigquery_ml..."
    mod_prefix = normalized[:2]
    if mod_prefix in _MODULE_DEFAULT_KEYS:
        target = _MODULE_DEFAULT_KEYS[mod_prefix]
        return PUBLIC_DATASETS.get(target) or WORKSHOP_TABLES[target]

    raise KeyError(
        f"Unknown dataset, vertical, or lesson identifier {vertical_or_lesson!r}. "
        f"Known public datasets: {sorted(PUBLIC_DATASETS)}; "
        f"known workshop tables: {sorted(WORKSHOP_TABLES)}."
    )


def resolve_gcs_corpus_uri(cfg: BqAiConfig, subdir: str = "") -> str:
    """Resolve a Tier 2 public GCS corpus key or a Tier 3 workshop bucket subdirectory URI."""
    cleaned = (subdir or "").strip()
    if cleaned in PUBLIC_GCS_CORPORA:
        return PUBLIC_GCS_CORPORA[cleaned]
    if cleaned.startswith("gs://"):
        if ".." in cleaned.split("/"):
            raise ValueError(f"Path traversal segment '..' is forbidden in GCS URI: {cleaned!r}")
        return cleaned

    rel = cleaned.strip("/")
    if rel:
        segments = rel.split("/")
        if any(seg in {"", ".", ".."} for seg in segments):
            raise ValueError(f"Invalid GCS subdirectory path: {subdir!r}")
        return f"gs://{cfg.gcs_bucket}/{rel}"
    return f"gs://{cfg.gcs_bucket}"


def build_billing_project_kwargs(cfg: BqAiConfig) -> dict[str, Any]:
    """Return BigQuery client kwargs always billing `cfg.project_id` (never public projects)."""
    project_id = (cfg.project_id or "").strip()
    if not project_id or is_placeholder_project(project_id):
        raise ValueError(
            "Cannot construct live BigQuery billing kwargs with an empty or placeholder "
            f"project_id ({project_id!r})."
        )
    if project_id.lower() in PUBLIC_BILLING_FORBIDDEN_PROJECTS:
        raise ValueError(
            f"BigQuery billing project must be the caller's project, never {project_id!r}."
        )
    return {
        "project": project_id,
        "location": cfg.bq_location,
    }


__all__ = [
    "PUBLIC_BILLING_FORBIDDEN_PROJECTS",
    "PUBLIC_DATASETS",
    "PUBLIC_GCS_CORPORA",
    "WORKSHOP_TABLES",
    "DatasetSpec",
    "build_billing_project_kwargs",
    "resolve_dataset_spec",
    "resolve_gcs_corpus_uri",
]
