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
"""Lesson 01.2 learner exercise: AI-readiness aspect gating & column-level aspect keys."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def evaluate_table_ai_gate(aspects: Mapping[str, Mapping[str, Any]]) -> tuple[bool, list[str]]:
    """Fail-closed Layer 1 metadata gate returning `(allowed, reasons)`.

    Deny access unless ALL conditions hold:
    1. `official-data-product-spec` has `tier == "GOLD"` and `is_certified is True`.
    2. `kc-ai-readiness` has `ai_approved is True` and `dq_gate_passed is True`.
    3. `kc-data-sensitivity` does NOT have `classification == "RESTRICTED_PII"` or
       `block_agent_queries is True`.
    """
    raise NotImplementedError("Implement fail-closed AI-readiness aspect evaluation.")


def format_column_aspect_key(
    project_id: str,
    location: str,
    aspect_type_id: str,
    column_name: str,
) -> str:
    """Return `{project}.{loc}.{aspect_type_id}@Schema.{column_name}` with validation.

    Raise `ValueError` if any component is empty after stripping whitespace.
    """
    raise NotImplementedError("Format column-scoped Dataplex aspect key.")


def can_attach_custom_aspect(table_fqn: str, owned_projects: set[str]) -> bool:
    """Return True only when `table_fqn` belongs to one of `owned_projects` (never public datasets)."""
    raise NotImplementedError("Reuse `check_fqn_allowed` to block read-only external datasets.")
