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
"""Lesson 04.2 exercise: Enforce DataProduct contract guards and ChangeRequest TTL checks."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any


def validate_data_product_bundle(
    *,
    asset_tables: Sequence[str],
    access_group_ids: Sequence[str],
    owner_emails: Sequence[str],
    refresh_cadence: str,
) -> list[str]:
    """Return a list of contract violations for a candidate `DataProduct` (empty if valid).

    Check:
    1. `1 <= len(asset_tables) <= 50`.
    2. `1 <= len(access_group_ids) <= 3`.
    3. At least 1 owner email present.
    4. `refresh_cadence` in `{'HOURLY', 'DAILY', 'WEEKLY', 'MONTHLY'}`.
    5. Zero tables from `kc_ai_lab.datasets.TRAP_TABLES` or `RESTRICTED_TABLES`.
    """
    raise NotImplementedError("Implement validate_data_product_bundle() for Lesson 04.2.")


def evaluate_workflow_eligibility(
    *,
    requires_cmek: bool,
    requires_vpc_sc: bool,
    age_days: int,
    ttl_days: int = 90,
) -> dict[str, Any]:
    """Check whether Preview Governance Workflows can handle a metadata edit or if GitOps is required.

    Rules:
    - If `requires_cmek` or `requires_vpc_sc`, return `mode='GITOPS_PR'` with compliance reasons.
    - Otherwise return `mode='GOVERNANCE_WORKFLOW'` and `expired=(age_days > ttl_days)`.
    """
    raise NotImplementedError("Implement evaluate_workflow_eligibility() for Lesson 04.2.")
