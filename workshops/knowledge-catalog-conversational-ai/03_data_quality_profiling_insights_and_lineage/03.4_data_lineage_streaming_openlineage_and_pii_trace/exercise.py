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
"""Lesson 03.4 exercise: Classify column-level PII leakage edges and validate OpenLineage payloads."""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from typing import Any


def classify_upstream_pii_risk(
    upstream_edges: Sequence[Mapping[str, str]],
    *,
    restricted_tables: Collection[str],
) -> dict[str, Any]:
    """Inspect upstream lineage edges and return `{'action': ..., 'hits': [...]}`.

    Each edge dict has keys `'source_fqn'`, `'source_field'`, `'target_field'`,
    and `'dependency_type'` (`'EXACT_COPY'` or `'OTHER'`).

    Rules:
    - Any edge whose source table basename belongs to `restricted_tables`:
      - `'EXACT_COPY'` -> `'BLOCK'` (auto-block downstream asset at Layer 1 gate, 0 B).
      - `'OTHER'` -> `'REVIEW'` (flag for security steward inspection).
    - No restricted upstream sources -> `'ALLOW'`.
    - `'BLOCK'` takes precedence over `'REVIEW'`.
    """
    raise NotImplementedError("Implement classify_upstream_pii_risk() for Lesson 03.4.")


def check_openlineage_payload_size(
    event: Mapping[str, Any],
    *,
    max_bytes: int = 5 * 1024 * 1024,
) -> int:
    """Return UTF-8 JSON byte size of `event`, raising `ValueError` if it exceeds `max_bytes`."""
    raise NotImplementedError("Implement check_openlineage_payload_size() for Lesson 03.4.")
