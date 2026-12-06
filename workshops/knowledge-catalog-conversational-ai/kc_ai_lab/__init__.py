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
"""Shared live-first runtime library for the Knowledge Catalog & Conversational AI workshop."""

from __future__ import annotations

from kc_ai_lab.ca_client import (
    ALLOWED_QUERY_DATA_ENGINES,
    HARD_MAX_SOURCES,
    RECOMMENDED_MAX_SOURCES,
    build_ca_job_labels,
    validate_agent_source_count,
    validate_chat_datasources,
    validate_query_data_engine,
)
from kc_ai_lab.catalog_ops import (
    MAX_LOOKUP_CONTEXT_RESOURCES,
    SCHEMA_JOIN_ASPECT_TYPE,
    validate_lookup_context_resources,
    validate_regional_alignment,
    validate_schema_join_aspects,
)
from kc_ai_lab.config import (
    DEFAULT_BQ_DATASET,
    DEFAULT_STUDIO_HOST,
    DEFAULT_STUDIO_PORT,
    MIN_BYTES_BILLED,
    WORKSHOP_ROOT,
    KcAiConfig,
    is_placeholder_project,
    load_config,
    load_dotenv_file,
    mask_identifier,
)
from kc_ai_lab.eval_metrics import compute_ablation_summary, load_eval_golden, paired_bootstrap_ci
from kc_ai_lab.ledger import active_resources, list_resources, mark_resource_status, record_resource
from kc_ai_lab.okf import load_okf_bundle, parse_okf_markdown, validate_okf_frontmatter
from kc_ai_lab.preflight import KcAiPreflightError, detect_runtime_environment, verify_gcp_preflight
from kc_ai_lab.pricing import (
    check_pricing_staleness,
    compute_billable_token_usage,
    estimate_bq_scan_cost_usd,
    estimate_gemini_cost_usd,
    load_pricing,
)
from kc_ai_lab.safety import SafetyVerdict, check_metadata_gate, screen_text_dlp_then_model_armor
from kc_ai_lab.sanitizer import sanitize_notebook_file, sanitize_text
from kc_ai_lab.sql_guard import (
    SqlGuardResult,
    SqlGuardViolation,
    is_readonly_sql,
    validate_sql_guardrails,
)
from kc_ai_lab.teardown import TeardownReport, teardown_owner

__all__ = [
    "ALLOWED_QUERY_DATA_ENGINES",
    "DEFAULT_BQ_DATASET",
    "DEFAULT_STUDIO_HOST",
    "DEFAULT_STUDIO_PORT",
    "HARD_MAX_SOURCES",
    "MAX_LOOKUP_CONTEXT_RESOURCES",
    "MIN_BYTES_BILLED",
    "RECOMMENDED_MAX_SOURCES",
    "SCHEMA_JOIN_ASPECT_TYPE",
    "WORKSHOP_ROOT",
    "KcAiConfig",
    "KcAiPreflightError",
    "SafetyVerdict",
    "SqlGuardResult",
    "SqlGuardViolation",
    "TeardownReport",
    "active_resources",
    "build_ca_job_labels",
    "check_metadata_gate",
    "check_pricing_staleness",
    "compute_ablation_summary",
    "compute_billable_token_usage",
    "detect_runtime_environment",
    "estimate_bq_scan_cost_usd",
    "estimate_gemini_cost_usd",
    "is_placeholder_project",
    "is_readonly_sql",
    "list_resources",
    "load_config",
    "load_dotenv_file",
    "load_eval_golden",
    "load_okf_bundle",
    "load_pricing",
    "mark_resource_status",
    "mask_identifier",
    "paired_bootstrap_ci",
    "parse_okf_markdown",
    "record_resource",
    "sanitize_notebook_file",
    "sanitize_text",
    "screen_text_dlp_then_model_armor",
    "teardown_owner",
    "validate_agent_source_count",
    "validate_chat_datasources",
    "validate_lookup_context_resources",
    "validate_okf_frontmatter",
    "validate_query_data_engine",
    "validate_regional_alignment",
    "validate_schema_join_aspects",
    "validate_sql_guardrails",
    "verify_gcp_preflight",
]
