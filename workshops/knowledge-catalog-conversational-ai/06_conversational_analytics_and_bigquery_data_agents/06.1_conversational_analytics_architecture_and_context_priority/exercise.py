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
"""Lesson 06.1 exercise: Implement 3-Tier Context Priority and Data Agent cost/source guards."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.ca_client import validate_agent_source_count  # noqa: E402, F401
from kc_ai_lab.config import MIN_BYTES_BILLED  # noqa: E402, F401
from kc_ai_lab.datasets import RESTRICTED_TABLES, TRAP_TABLES  # noqa: E402, F401


def resolve_context_priority(
    p1_examples: Sequence[Mapping[str, Any]],
    p2_terms: Sequence[Mapping[str, Any]],
    p3_instruction: str,
    *,
    question: str,
) -> dict[str, Any]:
    """Select the governing context tier (`P1`, `P2`, or `P3`) for `question`.

    Requirements:
    - Check `p1_examples` first (matching `triggers` case-insensitively); return `tier="P1"`.
    - Check `p2_terms` next (matching `display_name` or `synonyms`); return `tier="P2"`.
    - Fall back to `p3_instruction` with `tier="P3"`.
    - Include `matched` (label) and `overrode_lower_tiers` (`bool`) keys.
    """
    raise NotImplementedError("TODO(06.1): Implement 3-Tier Context Priority resolution.")


def audit_agent_sources(table_refs: Sequence[tuple[str, str, str]]) -> dict[str, Any]:
    """Audit `(project, dataset, table)` bindings against certification and count budgets.

    Requirements:
    - Reject any table listed in `TRAP_TABLES` or `RESTRICTED_TABLES` by raising `ValueError`.
    - Call `validate_agent_source_count(len(table_refs))` (`<= 20` recommended, `100` hard cap).
    - Return `{"count": len(table_refs), "warnings": warnings, "candidate_join_pairs": k*(k-1)//2}`.
    """
    raise NotImplementedError("TODO(06.1): Enforce trap/PII exclusion and source count budget.")


def build_guarded_conversation_options(max_bytes_billed: int) -> Any:
    """Build `geminidataanalytics.ConversationOptions` with `big_query_max_billed_bytes >= 50 MiB`.

    Requirements:
    - Reject booleans and integers below `MIN_BYTES_BILLED` (`52_428_800`) with `ValueError`.
    - Populate `DatasourceOptions(big_query_max_billed_bytes=wrappers_pb2.Int64Value(value=...))`.
    """
    raise NotImplementedError("TODO(06.1): Construct guarded ConversationOptions proto.")
