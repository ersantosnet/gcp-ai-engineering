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
"""Lesson 02.3 learner exercise: `schema-join` precedence, canonical pairs & fan-out detection."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any


def canonicalize_symmetric_pair(table_a: str, table_b: str) -> tuple[str, str]:
    """Return alphabetically ordered `(first, second)` lowercase table names; forbid self-empty names."""
    raise NotImplementedError("Canonicalize symmetric table pair for idempotent link IDs.")


def resolve_join_precedence(candidates: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Return winning join candidate using `USER > TABLE_CONSTRAINTS > QUERY_HISTORY > AGENT`.

    Raise `ValueError` on empty candidates or unrecognized `origin`.
    """
    raise NotImplementedError("Implement 4-level Data Relationship override precedence.")


def detect_join_fanout(left_rows: int, joined_rows: int) -> dict[str, Any]:
    """Return `{'fanout_detected': bool, 'expansion_ratio': float}` comparing post-join to left rows.

    Raise `ValueError` if `left_rows <= 0` or `joined_rows < 0`.
    """
    raise NotImplementedError("Detect many-to-many join row inflation.")
