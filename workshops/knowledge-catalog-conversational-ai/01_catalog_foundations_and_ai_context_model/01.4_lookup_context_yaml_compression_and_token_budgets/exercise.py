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
"""Lesson 01.4 learner exercise: Resource batching, strict options & token FinOps math."""

from __future__ import annotations

from collections.abc import Mapping, Sequence


def batch_context_resources(
    resources: Sequence[str],
    *,
    total_char_budget: int = 8000,
) -> list[tuple[list[str], int]]:
    """Deduplicate, sort deterministically, and split resources into batches of `<= 10`.

    Allocate `total_char_budget` proportionally across batches (each batch >= 1 char).
    Raise `ValueError` if `resources` is empty or `total_char_budget <= 0`.
    """
    raise NotImplementedError("Split >10 entries into valid lookup_context batches with budgets.")


def build_verified_options(
    output_format: str = "yaml",
    context_budget: int | None = None,
    *,
    extra: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Return validated `LookupContextRequest.options` allowing only `format` and `context_budget`.

    Reject conceptual view names (`BASIC`/`STANDARD`) or undocumented keys (`all_schema_fields`).
    """
    raise NotImplementedError("Validate LookupContextRequest.options strictly.")


def summarize_compression_savings(
    raw_text: str,
    context_text: str,
    *,
    queries_per_month: int = 10_000,
    model: str = "gemini-3.8-flash",
) -> dict[str, float | int]:
    """Compute estimated tokens (`ceil(len/4)`), percent reduction, and monthly USD saved."""
    raise NotImplementedError("Reuse `estimate_gemini_cost_usd` to quantify token savings.")
