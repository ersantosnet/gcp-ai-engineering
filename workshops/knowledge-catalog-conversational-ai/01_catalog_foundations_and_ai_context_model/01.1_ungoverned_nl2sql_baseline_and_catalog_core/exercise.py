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
"""Lesson 01.1 learner exercise: Trap quantification, `@bigquery` FQNs & migration mapping."""

from __future__ import annotations

from collections.abc import Mapping


def calculate_revenue_inflation_pct(reported_usd: float, certified_usd: float) -> float:
    """Return percentage inflation `((reported - certified) / certified) * 100`, rounded to 2 dp.

    Raise `ValueError` if `certified_usd <= 0`.
    """
    raise NotImplementedError("Implement percentage revenue inflation calculation.")


def classify_fintech_loan(dpd_bkt_cd: str, woff_flg: int, int_accr_bp: int) -> dict[str, object]:
    """Decode a single `fintech_loan_ledger` record using canonical FinTech rules.

    Expected keys:
    - `interest_rate_decimal`: `round(int_accr_bp / 10000.0, 6)`
    - `is_regulatory_default`: `True` when `dpd_bkt_cd == 'B4'` or `woff_flg == 1`
    - `is_dpd_30plus`: `True` when `dpd_bkt_cd in {'B2', 'B3', 'B4'}`
    """
    raise NotImplementedError("Decode basis points, Regulatory Default, and 30+ DPD flags.")


def build_entry_lookup_spec(
    project_id: str,
    bq_location: str,
    dataset: str,
    table: str,
) -> Mapping[str, str]:
    """Return `parent`, `entry_name`, and `fqn` for `CatalogServiceClient.lookup_entry`.

    Remember to normalize `bq_location` to lowercase (e.g. `US` -> `us`) and reuse
    `kc_ai_lab.catalog_ops.build_bigquery_entry_name`.
    """
    raise NotImplementedError("Build normalized Dataplex @bigquery lookup parameters.")


def is_exempt_from_data_catalog_deprecation(artifact_kind: str) -> bool:
    """Return True only for BigQuery policy tags / taxonomies (exempt from `2026-06-01` removal)."""
    raise NotImplementedError("Check Data Catalog 2026-06-01 deprecation exemption.")
