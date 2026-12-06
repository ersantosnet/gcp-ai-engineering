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
"""Lesson 08.4 exercise: 3-layer safety gate, Model Armor & BigQuery zero-content telemetry."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def evaluate_layer1_sql_gate(sql: str) -> dict[str, Any]:
    """Run `adk_agents.guarded_analyst.agent.metadata_first_before_tool` and normalize the verdict.

    Return `{"allowed": bool, "bytes_billed": 0, "detail": str | list[str]}`.
    """
    raise NotImplementedError("Implement evaluate_layer1_sql_gate for Lesson 08.4.")


def build_safety_and_telemetry_plugins(cfg: Any) -> tuple[Any, Any]:
    """Return `(ModelArmorPlugin, BigQueryAgentAnalyticsPlugin)` with fail-closed & zero-content config."""
    raise NotImplementedError("Implement build_safety_and_telemetry_plugins for Lesson 08.4.")


def verify_zero_content_otel_env(environ: Mapping[str, str]) -> tuple[bool, list[str]]:
    """Verify both zero-content OTel span environment flags are set to their safe values."""
    raise NotImplementedError("Implement verify_zero_content_otel_env for Lesson 08.4.")
