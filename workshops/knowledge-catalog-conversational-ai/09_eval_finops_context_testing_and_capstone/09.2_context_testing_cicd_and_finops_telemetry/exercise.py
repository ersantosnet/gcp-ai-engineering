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
"""Lesson 09.2 exercise: OKF/Skill CI audit, FinOps labels & `billableTokenUsage` estimator."""

from __future__ import annotations

import datetime
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any


def audit_skills_and_okf(workshop_root: Path) -> dict[str, Any]:
    """Validate OKF v0.2 bundle, read-only `catalog.yaml`, and both `skills/*/SKILL.md` files."""
    raise NotImplementedError("Implement audit_skills_and_okf for Lesson 09.2.")


def build_finops_label_bundle(data_agent_id: str) -> dict[str, dict[str, str]]:
    """Return Conversational Analytics `ca-bq-job` labels and Data Lineage workload labels."""
    raise NotImplementedError("Implement build_finops_label_bundle for Lesson 09.2.")


def estimate_monthly_finops(
    doc_usage_records: Sequence[Mapping[str, Any]],
    total_bq_bytes: int,
    *,
    model: str = "gemini-3.8-flash",
    as_of: datetime.date | None = None,
) -> dict[str, Any]:
    """Sum `DATA_DOCUMENTATION` costs (billing `thoughtsTokenCount` as output) + BQ scan + staleness."""
    raise NotImplementedError("Implement estimate_monthly_finops for Lesson 09.2.")
