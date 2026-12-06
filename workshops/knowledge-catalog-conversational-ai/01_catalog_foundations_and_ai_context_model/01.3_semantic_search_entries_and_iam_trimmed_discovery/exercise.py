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
"""Lesson 01.3 learner exercise: Safe query composition & discovery recall metrics."""

from __future__ import annotations

from collections.abc import Collection, Sequence


def compose_certified_search_query(
    user_prompt: str,
    project_id: str,
    dataset: str,
    *,
    column_filter: str | None = None,
) -> str:
    """Build a hardened BigQuery table search query preventing predicate injection.

    Requirements:
    - Strip punctuation/operators (`:`, `=`, `-`, `(`, `)`) and boolean words (`AND`, `OR`, `NOT`)
      from `user_prompt` and wrap remaining words in `(...)`.
    - Always append `system=BIGQUERY`, `type=bigquery-table`, `parent:{dataset}`,
      `aspect:{project_id}.global.official-data-product-spec.is_certified=true`, and
      `-aspect:{project_id}.global.kc-data-sensitivity.classification=RESTRICTED_PII`.
    - Append `column:{column_filter}` when `column_filter` is non-empty.
    """
    raise NotImplementedError("Implement hardened certified search query builder.")


def compute_recall_and_mrr(
    expected_tables: Collection[str],
    ranked_results: Sequence[str],
    *,
    k: int = 5,
) -> dict[str, float]:
    """Compute `recall_at_k` and `mrr` (Mean Reciprocal Rank of first relevant hit) rounded to 4 dp.

    Raise `ValueError` if `k <= 0` or `expected_tables` is empty.
    """
    raise NotImplementedError("Compute discovery recall@k and reciprocal rank.")


def choose_search_mode(user_query: str) -> tuple[bool, str]:
    """Choose `(semantic_search, reason)`: False for exact snake_case identifiers, True otherwise."""
    raise NotImplementedError("Select keyword vs semantic search mode based on query shape.")
