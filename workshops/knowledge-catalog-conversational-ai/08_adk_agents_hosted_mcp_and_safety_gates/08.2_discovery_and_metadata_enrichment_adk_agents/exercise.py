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
"""Lesson 08.2 exercise: NestedAgentLoader check, candidate reranker & HITL enrichment helper."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any


def validate_adk_package_path(agent_py_path: Path, workshop_root: Path) -> bool:
    """Return True iff every parent folder relative to `workshop_root` is identifier-safe.

    Must reject digit-prefixed and dotted folder names (such as `08.2_*`) that break
    ADK `NestedAgentLoader`.
    """
    raise NotImplementedError("Implement validate_adk_package_path for Lesson 08.2.")


def rerank_discovery_candidates(
    candidates: Sequence[Mapping[str, Any]],
    *,
    max_resources: int = 10,
) -> list[dict[str, Any]]:
    """Drop `TRAP_TABLES` and `RESTRICTED_TABLES`, prioritize `CERTIFIED_TABLES`, cap at `<= 10`."""
    raise NotImplementedError("Implement rerank_discovery_candidates for Lesson 08.2.")


def prepare_hitl_enrichment(
    entry_name: str,
    current_overview: str,
    proposed_overview: str,
    summary: str,
) -> dict[str, Any]:
    """Compute a unified diff and return an unapproved (`approved=False`) changeRequest preview."""
    raise NotImplementedError("Implement prepare_hitl_enrichment for Lesson 08.2.")
