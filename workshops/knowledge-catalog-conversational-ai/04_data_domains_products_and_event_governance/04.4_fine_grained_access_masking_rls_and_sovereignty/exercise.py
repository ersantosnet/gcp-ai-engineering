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
"""Lesson 04.4 exercise: Verify RLS lockout safety, masking rules & CMEK compliance gates."""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence


def detect_rls_lockout(
    policies: Sequence[Mapping[str, object]],
    *,
    required_principals: Collection[str],
) -> list[str]:
    """Return principals from `required_principals` that would silently see 0 rows under RLS.

    Each policy dict contains `'grantees'` (sequence of principal strings) and
    `'filter_expr'` (SQL string). Remember: if `policies` is empty, RLS is inactive (`[]`).
    If at least 1 policy exists, any principal absent from every policy's `'grantees'` is locked out.
    """
    raise NotImplementedError("Implement detect_rls_lockout() for Lesson 04.4.")


def check_cmek_readiness(
    capabilities: Sequence[str],
    *,
    non_cmek_capabilities: Collection[str],
) -> dict[str, object]:
    """Return `{'compliant': bool, 'blocked': sorted_list}` against CMEK requirements.

    Must catch `data_lineage`, `knowledge_studio`, `context_sets`, `enrichment_tasks`,
    and `governance_workflows` when passed in `non_cmek_capabilities`.
    """
    raise NotImplementedError("Implement check_cmek_readiness() for Lesson 04.4.")


def should_preserve_during_dc_deprecation(resource_kind: str) -> bool:
    """Return `True` for Data Catalog policy tags / taxonomies exempt from `2026-06-01` deprecation."""
    raise NotImplementedError("Implement should_preserve_during_dc_deprecation() for Lesson 04.4.")
