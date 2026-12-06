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
"""Lesson 03.3 exercise: Plan Enrichment Task batches and enforce auto-publish graduation."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any


def partition_enrichment_resources(
    resources: Sequence[str],
    *,
    max_per_task: int = 500,
) -> list[list[str]]:
    """Split target catalog resources into task chunks bounded by `max_per_task` (`<= 500`).

    Raise `ValueError` if `max_per_task <= 0` or `max_per_task > 500`.
    """
    raise NotImplementedError("Implement partition_enrichment_resources() for Lesson 03.3.")


def chunk_proposal_batches(
    proposals: Sequence[dict[str, Any]],
    *,
    max_per_batch: int = 250,
) -> list[list[dict[str, Any]]]:
    """Slice steward review proposals into batches of at most `250` items.

    Raise `ValueError` if `max_per_batch <= 0` or `max_per_batch > 250`.
    """
    raise NotImplementedError("Implement chunk_proposal_batches() for Lesson 03.3.")


def recommend_maturity_tier(
    *,
    has_external_sops: bool,
    consecutive_passing_audits: int,
    proposal_confidence: float,
    human_accuracy: float,
    auto_accuracy: float,
    has_feedback_loop: bool = False,
) -> str:
    """Return `'Basic'`, `'Grounded'`, `'Automated'`, or `'Self-learning'` using guarded rules.

    Rules:
    - Without external SOPs -> `'Basic'`.
    - With SOPs, but fewer than 2 passing audits OR confidence < 0.85 OR
      `(human_accuracy - auto_accuracy) > 0.05` -> `'Grounded'`.
    - Passing both thresholds with >= 2 audits and `has_feedback_loop=True` -> `'Self-learning'`.
    - Otherwise -> `'Automated'`.
    """
    raise NotImplementedError("Implement recommend_maturity_tier() for Lesson 03.3.")
