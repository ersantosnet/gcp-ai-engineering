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
"""Shared cloud-native runtime package for the BigQuery AI, ML & Unstructured Data workshop."""

from __future__ import annotations

from bq_ai_lab import (
    config,
    datasets,
    ledger,
    plots,
    preflight,
    pricing,
    safety,
    sanitizer,
    sql_guard,
    sql_runner,
    teardown,
)
from bq_ai_lab.config import (
    BQ_AI_STUDIO_PORT,
    CANONICAL_MODELS,
    DEFAULT_MAX_BYTES_BILLED,
    DEFAULT_STUDIO_PORT,
    MIN_BYTES_BILLED,
    BqAiConfig,
    mask_identifier,
    resolve_model_location,
)
from bq_ai_lab.datasets import (
    PUBLIC_DATASETS,
    PUBLIC_GCS_CORPORA,
    WORKSHOP_TABLES,
    DatasetSpec,
    build_billing_project_kwargs,
    resolve_dataset_spec,
    resolve_gcs_corpus_uri,
)
from bq_ai_lab.ledger import (
    DEFAULT_LEDGER_PATH,
    active_resources,
    list_resources,
    mark_resource_status,
    record_resource,
    resolve_ledger_path,
)
from bq_ai_lab.plots import (
    DEFAULT_DPI,
    configure_plot_style,
    plot_forecast_band,
    plot_metric_comparison,
    save_figure,
)
from bq_ai_lab.preflight import (
    BqAiPreflightError,
    is_colab_enterprise,
    maybe_authenticate_colab,
    verify_gcp_preflight,
)
from bq_ai_lab.pricing import (
    CostEstimate,
    check_pricing_staleness,
    estimate_workload_cost,
    load_pricing,
)
from bq_ai_lab.safety import (
    SafetyVerdict,
    deidentify_with_dlp,
    screen_text_dlp_then_model_armor,
    screen_with_model_armor,
)
from bq_ai_lab.sanitizer import (
    sanitize_dict,
    sanitize_notebook_file,
    sanitize_text,
)
from bq_ai_lab.sql_guard import (
    SqlGuardResult,
    SqlGuardViolation,
    is_readonly_sql,
    validate_sql_guardrails,
)
from bq_ai_lab.sql_runner import (
    QueryEstimate,
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)
from bq_ai_lab.teardown import (
    TeardownReport,
    teardown_all,
    teardown_owner,
)

__version__ = "2.0.0"

__all__ = [
    "BQ_AI_STUDIO_PORT",
    "CANONICAL_MODELS",
    "DEFAULT_DPI",
    "DEFAULT_LEDGER_PATH",
    "DEFAULT_MAX_BYTES_BILLED",
    "DEFAULT_STUDIO_PORT",
    "MIN_BYTES_BILLED",
    "PUBLIC_DATASETS",
    "PUBLIC_GCS_CORPORA",
    "WORKSHOP_TABLES",
    "BqAiConfig",
    "BqAiPreflightError",
    "CostEstimate",
    "DatasetSpec",
    "QueryEstimate",
    "SafetyVerdict",
    "SqlGuardResult",
    "SqlGuardViolation",
    "TeardownReport",
    "__version__",
    "active_resources",
    "build_billing_project_kwargs",
    "check_pricing_staleness",
    "config",
    "configure_plot_style",
    "datasets",
    "deidentify_with_dlp",
    "dry_run_query",
    "estimate_workload_cost",
    "execute_query_guarded",
    "is_colab_enterprise",
    "is_readonly_sql",
    "ledger",
    "list_resources",
    "load_pricing",
    "mark_resource_status",
    "mask_identifier",
    "maybe_authenticate_colab",
    "plot_forecast_band",
    "plot_metric_comparison",
    "plots",
    "preflight",
    "pricing",
    "record_resource",
    "render_sql_template",
    "resolve_dataset_spec",
    "resolve_gcs_corpus_uri",
    "resolve_ledger_path",
    "resolve_model_location",
    "safety",
    "sanitize_dict",
    "sanitize_notebook_file",
    "sanitize_text",
    "sanitizer",
    "save_figure",
    "screen_text_dlp_then_model_armor",
    "screen_with_model_armor",
    "sql_guard",
    "sql_runner",
    "teardown",
    "teardown_all",
    "teardown_owner",
    "validate_sql_guardrails",
    "verify_gcp_preflight",
]
