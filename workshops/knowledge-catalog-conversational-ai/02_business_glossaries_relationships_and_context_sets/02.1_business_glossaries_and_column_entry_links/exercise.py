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
"""Lesson 02.1 learner exercise: Synonym resolution & column EntryLink directionality."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def resolve_synonym_to_term(phrase: str, glossary_seed: Mapping[str, Any]) -> dict[str, Any] | None:
    """Match a user phrase (case-insensitive) against term `term_id`, `display_name`, or `synonyms`.

    Return the matching term dictionary from `glossary_seed['terms']`, or `None` when unmatched.
    """
    raise NotImplementedError("Resolve user business synonym against glossary_seed.json.")


def find_terms_for_column(
    dataset_table_column: str,
    glossary_seed: Mapping[str, Any],
) -> list[str]:
    """Return sorted `term_id` values linked to `dataset.table.column` (forward SOURCE lookup)."""
    raise NotImplementedError("List all glossary term IDs linked to a physical column.")


def validate_definition_link_direction(
    source_name: str,
    source_path: str,
    target_name: str,
) -> None:
    """Verify `definition` link puts BigQuery `@bigquery` entry + `Schema.<col>` as SOURCE and `@dataplex` term as TARGET."""
    raise NotImplementedError("Enforce SOURCE=column and TARGET=glossary term invariant.")
