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
"""Lesson 04.1 exercise: Classify legacy Lake Zones vs Data Domains and order teardown."""

from __future__ import annotations

from collections.abc import Mapping


def classify_legacy_vs_domain(candidate_name: str, *, groups_by_storage_stage: bool) -> str:
    """Return `'LEGACY_LAKE_ZONE'` or `'DATA_DOMAIN'` for a proposed governance grouping.

    Rules:
    - If `groups_by_storage_stage=True`, always return `'LEGACY_LAKE_ZONE'`.
    - If `candidate_name` (lowercased, split on `-`/`_`) consists solely of storage-stage words
      (`raw`, `curated`, `bronze`, `silver`, `gold`, `landing`, `staging`, `zone`), return
      `'LEGACY_LAKE_ZONE'`.
    - Otherwise return `'DATA_DOMAIN'`.
    """
    raise NotImplementedError("Implement classify_legacy_vs_domain() for Lesson 04.1.")


def compute_domain_teardown_order(parent_map: Mapping[str, str | None]) -> list[str]:
    """Return domain IDs ordered deepest-first so child subdomains delete before parents.

    Raise `ValueError` if any cycle exists or if nesting depth exceeds `5` levels.
    """
    raise NotImplementedError("Implement compute_domain_teardown_order() for Lesson 04.1.")


def check_domain_quotas(
    *,
    nesting_depth: int,
    direct_subdomains: int,
    regional_domains: int,
    bound_resources: int,
) -> list[str]:
    """Return a list of violated Preview Data Domain quotas (empty list when all fit)."""
    raise NotImplementedError("Implement check_domain_quotas() for Lesson 04.1.")
