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
"""Lesson 05.1 Exercise: Build a dbt Core -> Knowledge Catalog & OpenLineage v1 extractor."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

OPENLINEAGE_MAX_BYTES: int = 5_000_000


def merge_dbt_manifest_and_catalog(
    manifest: Mapping[str, Any],
    catalog: Mapping[str, Any],
) -> tuple[list[dict[str, Any]], list[str]]:
    """Join dbt `manifest.json` models with `catalog.json` physical stats.

    Requirements:
    - Include only nodes where `resource_type == "model"`.
    - Preserve `num_rows = None` when a model is absent from `catalog.json` (never zero-fill).
    - Return `(merged_models, missing_model_names)`.
    """
    raise NotImplementedError(
        "Implement merge_dbt_manifest_and_catalog() to join manifest.json and catalog.json."
    )


def build_metadata_import_items(
    merged_models: Sequence[Mapping[str, Any]],
    metrics: Mapping[str, Any],
    *,
    project_id: str,
    bq_location: str = "US",
    aspect_location: str = "us-central1",
) -> list[dict[str, Any]]:
    """Convert merged dbt models and MetricFlow metrics into `ImportItem` JSONL dicts.

    Requirements:
    - Target `@bigquery` entry names via `kc_ai_lab.catalog_ops.build_bigquery_entry_name()`.
    - Attach `official-data-product-spec`, `dbt-model-schema-doc`, and (when matched) `dbt-metricflow-spec`.
    - Populate `aspectKeys` explicitly with sorted aspect keys.
    """
    raise NotImplementedError(
        "Implement build_metadata_import_items() emitting Knowledge Catalog ImportItem records."
    )


def build_openlineage_run_event(
    model: Mapping[str, Any],
    sources: Mapping[str, Any],
    *,
    project_id: str,
    dbt_project_name: str,
    event_time: str,
) -> dict[str, Any]:
    """Build a single OpenLineage v1 `COMPLETE` `RunEvent` for one dbt model.

    Requirements:
    - Use `namespace: "bigquery"` and lowercase `project.dataset.table` names with no backticks.
    - Include a `schema` facet on the output dataset.
    """
    raise NotImplementedError(
        "Implement build_openlineage_run_event() producing a valid OpenLineage v1 RunEvent dict."
    )


def enforce_openlineage_payload_cap(
    event: Mapping[str, Any],
    *,
    max_bytes: int = OPENLINEAGE_MAX_BYTES,
) -> int:
    """Measure compact UTF-8 JSON size and raise `ValueError` if `>= max_bytes` (< 5 MB cap)."""
    raise NotImplementedError(
        "Implement enforce_openlineage_payload_cap() enforcing the < 5 MB OpenLineage limit."
    )


def build_dbt_sync_report(
    manifest: Mapping[str, Any],
    catalog: Mapping[str, Any],
    *,
    project_id: str,
) -> dict[str, Any]:
    """Orchestrate extraction and return coverage, ImportItem count, JSONL size, and max OL bytes."""
    raise NotImplementedError(
        "Implement build_dbt_sync_report() combining all extractor functions."
    )
