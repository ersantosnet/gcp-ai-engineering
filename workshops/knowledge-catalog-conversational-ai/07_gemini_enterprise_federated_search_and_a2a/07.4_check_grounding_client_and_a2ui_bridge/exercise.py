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
"""Lesson 07.4 exercise: Build `FactChunk`s, keyword-only `CheckGroundingClient`, and A2UI card."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def glossary_to_fact_chunks(
    glossary_seed: Mapping[str, Any],
    *,
    max_facts: int = 200,
) -> list[Any]:
    """Convert `data/glossary_seed.json` terms into `FactChunk` objects (`1 <= max_facts <= 200`)."""
    raise NotImplementedError("TODO(07.4): Convert glossary terms into keyword-only FactChunk objects.")


def build_grounding_client(
    project_id: str | None,
    *,
    location: str = "global",
    citation_threshold: float = 0.6,
    max_facts: int = 200,
) -> Any:
    """Instantiate `CheckGroundingClient` strictly with keyword arguments and `GroundingLimits`."""
    raise NotImplementedError("TODO(07.4): Construct keyword-only CheckGroundingClient.")


def build_a2ui_grounding_card(
    answer_text: str,
    result: Any,
    *,
    schema_version: str = "0.9",
    citation_threshold: float = 0.6,
) -> dict[str, Any]:
    """Build a declarative A2UI (`'0.8'` or `'0.9'`) dict from a `GroundingResult`.

    Mark `verified=True` ONLY when `result.status is GroundingStatus.OK` and
    `result.support_score is not None and result.support_score >= citation_threshold`.
    """
    raise NotImplementedError("TODO(07.4): Map GroundingResult into a declarative A2UI card.")
