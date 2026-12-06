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
"""Lesson 06.2 exercise: Build context-as-code `DataAgent` (`v1`) requests and JSON exports."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.ca_client import (  # noqa: E402, F401
    build_bigquery_data_agent,
    build_schema_relationship,
)
from kc_ai_lab.config import AIP122_ID_RE, MIN_BYTES_BILLED  # noqa: E402, F401


def glossary_seed_to_terms(
    glossary_seed: Mapping[str, Any],
    *,
    category_id: str | None = None,
) -> list[dict[str, Any]]:
    """Convert `data/glossary_seed.json` entries into `GlossaryTerm` (`v1`) keyword dicts.

    Requirements:
    - Optionally filter terms by `category_id` when provided.
    - Emit dicts with keys `display_name`, `description`, and `labels` (mapped from `synonyms`).
    - Do NOT pass an unsupported `synonyms` key to `geminidataanalytics.GlossaryTerm`.
    """
    raise NotImplementedError("TODO(06.2): Transform glossary_seed into GlossaryTerm dicts.")


def build_domain_create_request(
    project_id: str,
    location: str,
    data_agent_id: str,
    *,
    dataset: str,
    table_ids: Sequence[str],
    example_queries: Sequence[Any],
    glossary_terms: Sequence[Mapping[str, Any]],
    relationships: Sequence[tuple[str, str, str, str]],
    max_bytes_billed: int = MIN_BYTES_BILLED,
) -> Any:
    """Assemble a validated `geminidataanalytics.CreateDataAgentRequest` (`v1`).

    Requirements:
    - Validate `data_agent_id` matches `AIP122_ID_RE` and `max_bytes_billed >= MIN_BYTES_BILLED`.
    - Attach `Context.SchemaRelationship` entries via `build_schema_relationship`.
    - Attach `DatasourceOptions(big_query_max_billed_bytes=Int64Value(value=max_bytes_billed))`.
    """
    raise NotImplementedError("TODO(06.2): Build validated CreateDataAgentRequest (v1).")


def export_agent_context_as_code(request: Any) -> dict[str, Any]:
    """Serialize `CreateDataAgentRequest` to a deterministic JSON-compatible dict for Git diffs."""
    raise NotImplementedError("TODO(06.2): Export CreateDataAgentRequest with proto.Message.to_dict.")
