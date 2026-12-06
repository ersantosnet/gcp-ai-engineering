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
"""Lesson 08.3 exercise: read-only Data Agent / BigQuery toolsets & compiled `Workflow` DAG."""

from __future__ import annotations

from typing import Any


def build_readonly_data_agent_toolset() -> Any:
    """Return `DataAgentToolset` with `enable_data_agent_modification=False` (3 read-only tools)."""
    raise NotImplementedError("Implement build_readonly_data_agent_toolset for Lesson 08.3.")


def build_readonly_bigquery_toolset(cfg: Any) -> Any:
    """Return `google.adk.integrations.bigquery.BigQueryToolset` with `WriteMode.BLOCKED`.

    Must also enforce `maximum_bytes_billed >= MIN_BYTES_BILLED` and attach `ca-bq-job` labels.
    """
    raise NotImplementedError("Implement build_readonly_bigquery_toolset for Lesson 08.3.")


def build_analytics_workflow(cfg: Any) -> Any:
    """Compose 3 `LlmAgent` stages directly inside a `google.adk.workflow.Workflow` DAG."""
    raise NotImplementedError("Implement build_analytics_workflow for Lesson 08.3.")
