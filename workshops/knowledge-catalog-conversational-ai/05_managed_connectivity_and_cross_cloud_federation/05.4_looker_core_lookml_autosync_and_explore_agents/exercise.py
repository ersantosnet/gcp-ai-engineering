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
"""Lesson 05.4 Exercise: LookML AI curation parser & Looker Explore Data Agent builder."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any


def parse_lookml_view(text: str) -> dict[str, Any]:
    """Parse a `.view.lkml` file including nested `allowed_value` blocks.

    Requirements:
    - Extract `view`, `sql_table_name`, `label`, `description`, and all `dimension`/`measure` blocks.
    - Handle nested `allowed_value: { label: "..." value: "..." }` blocks without truncating `status`.
    - Capture `hidden`, `synonyms`, `filters`, `label`, `description`, and `primary_key`.
    """
    raise NotImplementedError(
        "Implement parse_lookml_view() with brace-balanced block extraction."
    )


def parse_lookml_model(text: str, *, model_name: str = "retail_analytics") -> dict[str, Any]:
    """Parse `connection`, `include`, and `explore` declarations from a `.model.lkml` file."""
    raise NotImplementedError(
        "Implement parse_lookml_model() extracting connection, includes, and explores."
    )


def parse_lookml_dashboard(text: str) -> dict[str, Any]:
    """Parse a YAML `.dashboard.lkml` file and extract `dashboard`, `agent`, and `elements`."""
    raise NotImplementedError(
        "Implement parse_lookml_dashboard() using yaml.safe_load() and reading `agent:`."
    )


def score_lookml_ai_curation(view: Mapping[str, Any]) -> dict[str, Any]:
    """Score AI-readiness curation over visible fields only (exclude `hidden: yes`)."""
    raise NotImplementedError(
        "Implement score_lookml_ai_curation() excluding hidden surrogate keys."
    )


def build_looker_explore_agent_spec(
    *,
    looker_instance_uri: str,
    model_name: str,
    explores: Sequence[Mapping[str, Any]],
    dashboard_agent: str,
) -> dict[str, Any]:
    """Enforce `1 <= len(explores) <= 5`, validate `Chat` v1 routing, and build SDK protos."""
    raise NotImplementedError(
        "Implement build_looker_explore_agent_spec() enforcing <= 5 Explores and Chat v1 routing."
    )
