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
"""Lesson 05.3 Exercise: SAP BDC (Preview) CSN/ORD harvesting, keyless WIF & Delta Sharing."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any


def assert_wif_no_static_keys(spec: Mapping[str, Any]) -> None:
    """Require `auth_mode == 'workload_identity_federation'` and reject static SA JSON keys.

    Requirements:
    - Raise `ValueError` for any auth mode other than `workload_identity_federation`.
    - Recursively reject forbidden key fields (`private_key`, `service_account_key`,
      `service_account_json`, etc.) and any `"type": "service_account"` object.
    """
    raise NotImplementedError(
        "Implement assert_wif_no_static_keys() to guarantee zero static SA JSON keys."
    )


def validate_sap_bdc_blueprint(spec: Mapping[str, Any]) -> dict[str, Any]:
    """Validate `sap_bdc_csn_delta_sharing.json` structure, ORD path, CSN list & Secret URI."""
    raise NotImplementedError(
        "Implement validate_sap_bdc_blueprint() enforcing CSN, ORD, WIF, and Secret Manager URI rules."
    )


def convert_csn_entity_to_kc_entry(
    csn_def: Mapping[str, Any],
    *,
    project_id: str,
    location: str = "us-central1",
    entry_group_id: str = "sap-bdc-csn",
) -> dict[str, Any]:
    """Convert a CSN entity (with `cds.*` types, keys, and currency annotations) to a KC Entry."""
    raise NotImplementedError(
        "Implement convert_csn_entity_to_kc_entry() preserving primary keys and currency bindings."
    )


def build_biglake_delta_sharing_contract(
    spec: Mapping[str, Any],
    *,
    project_id: str,
    location: str = "us-central1",
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Render a zero-copy BigLake Delta Sharing + WIF provider contract."""
    raise NotImplementedError(
        "Implement build_biglake_delta_sharing_contract() referencing WIF and Secret Manager."
    )


def build_bidirectional_lineage_edges(
    csn_entries: Sequence[Mapping[str, Any]],
    *,
    project_id: str,
    bq_dataset: str = "kc_ai_workshop",
    published_gcp_product: str = "retail_fct_orders_certified",
) -> list[dict[str, str]]:
    """Return both `inbound` (SAP -> BigLake -> BQ) and `outbound` (GCP -> SAP) lineage edges."""
    raise NotImplementedError(
        "Implement build_bidirectional_lineage_edges() modeling two-way lineage."
    )
