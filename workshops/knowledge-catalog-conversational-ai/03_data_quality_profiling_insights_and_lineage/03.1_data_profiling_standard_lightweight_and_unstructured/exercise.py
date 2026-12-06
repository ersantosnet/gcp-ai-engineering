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
"""Lesson 03.1 exercise: Build a PII-safe profiling matrix across all three scan modes."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from google.cloud import dataplex_v1


def build_pii_safe_lightweight_scan(
    *,
    project_id: str,
    dataset: str,
    table: str,
    pii_columns: Sequence[str],
    service_account_email: str,
    sampling_percent: float = 20.0,
) -> dataplex_v1.DataScan:
    """Build a `LIGHTWEIGHT` profile `DataScan` that excludes PII columns and binds a domain SA.

    Requirements:
    1. Validate `0.0 < sampling_percent <= 100.0` (raise `ValueError` otherwise).
    2. Set `mode=dataplex_v1.DataProfileSpec.Mode.LIGHTWEIGHT`.
    3. Pass `pii_columns` via `exclude_fields=DataProfileSpec.SelectedFields(...)`.
    4. Disable `catalog_publishing_enabled` whenever `pii_columns` is empty on a restricted table,
       or enable publishing only after excluding all provided `pii_columns`.
    5. Bind `execution_identity` to `ExecutionIdentity.ServiceAccount(email=service_account_email)`.
    """
    raise NotImplementedError("Implement build_pii_safe_lightweight_scan() for Lesson 03.1.")


def build_sop_unstructured_request(
    *,
    project_id: str,
    location: str,
    dataset: str,
    object_table: str = "obj_governance_sops",
    scan_id: str = "kc-ai-sops-graph-profile",
    service_account_email: str | None = None,
) -> dict[str, Any]:
    """Delegate to `kc_ai_lab.catalog_ops.build_unstructured_profile_rest_request`.

    Requirements:
    1. Format the BigQuery Object Table resource URI (`//bigquery.googleapis.com/projects/...`).
    2. Prefix `service_account_email` with `serviceAccount:` when provided.
    3. Return the REST v1 request dict (`method`, `url`, `json`) targeting `dataScans`.
    """
    raise NotImplementedError("Implement build_sop_unstructured_request() for Lesson 03.1.")


def choose_profile_mode(
    *,
    is_unstructured: bool,
    is_certified_gold: bool,
    table_bytes: int,
    standard_budget_bytes: int = 500 * 1024**3,
) -> str:
    """Select `'UNSTRUCTURED'`, `'STANDARD'`, or `'LIGHTWEIGHT'` based on modality, tier, and size.

    Rules:
    - Unstructured Object Tables always return `'UNSTRUCTURED'`.
    - Certified GOLD tables within `standard_budget_bytes` return `'STANDARD'`.
    - All other structured tables return `'LIGHTWEIGHT'` to curb compute spend.
    """
    raise NotImplementedError("Implement choose_profile_mode() for Lesson 03.1.")
