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
"""Lesson 03.2 exercise: Build a rules-as-code GitOps validator and fail-closed AI gate."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from google.cloud import dataplex_v1
from kc_ai_lab.safety import SafetyVerdict


def validate_gitops_dq_file(yaml_path: Path, *, require_all_seven_dims: bool = False) -> list[str]:
    """Validate an Auto DQ YAML file against `DataQualitySpec.from_json` and return rule issues.

    Requirements:
    1. Parse YAML and call `dataplex_v1.DataQualitySpec.from_json(...)`.
    2. Record an issue if `len(spec.rules)` is `0` or exceeds `1000`.
    3. Record an issue if `catalog_publishing_enabled` is `False`.
    4. When `require_all_seven_dims=True`, verify all 7 standard dimensions appear.
    5. Return an empty list when every check passes.
    """
    raise NotImplementedError("Implement validate_gitops_dq_file() for Lesson 03.2.")


def build_freshness_template_rule(
    *,
    rule_name: str,
    template_resource_name: str,
    date_column: str,
    max_age_days: int = 14,
) -> dataplex_v1.DataQualityRule:
    """Create a `FRESHNESS` `DataQualityRule` referencing a reusable rule template.

    Use `dataplex_v1.DataQualityRule.TemplateReference(name=..., values=...)` where each map
    value is wrapped in `dataplex_v1.DataQualityRule.TemplateReference.ParameterValue(value=...)`.
    """
    raise NotImplementedError("Implement build_freshness_template_rule() for Lesson 03.2.")


def gate_from_scorecard_aspect(
    *,
    table: str,
    sensitivity: str,
    tier: str,
    is_certified: bool,
    scorecard_aspect: Mapping[str, object] | None,
) -> SafetyVerdict:
    """Evaluate `check_metadata_gate()` fail-closed from a `data-quality-scorecard` mapping.

    A missing scorecard (`None`) or any value other than `scorecard_aspect.get("passed") is True`
    must set `dq_passed=False` so unverified tables are blocked at `0 B` billed.
    """
    raise NotImplementedError("Implement gate_from_scorecard_aspect() for Lesson 03.2.")
