#!/usr/bin/env python3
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
"""Learner exercise for Lesson l03_2: BigQueryToolset and Knowledge Catalog."""

from __future__ import annotations

from google.adk.integrations.bigquery import BigQueryToolset
from google.adk.integrations.bigquery.config import BigQueryToolConfig


def build_readonly_bq_config(max_bytes_mb: int = 50, max_rows: int = 20) -> BigQueryToolConfig:
    """Create a read-only `BigQueryToolConfig` with a MiB cap and row limit.

    TODO:
      1. Validate `max_bytes_mb >= 10` (raising `ValueError` otherwise).
      2. Return `BigQueryToolConfig(write_mode=WriteMode.BLOCKED,
         maximum_bytes_billed=max_bytes_mb * 1024 * 1024, max_query_result_rows=max_rows,
         location="US", application_name="thelook_analyst_basics")`.
    """
    raise NotImplementedError("TODO: implement build_readonly_bq_config() in l03_2/exercise.py")


def build_filtered_bq_toolset(config: BigQueryToolConfig) -> BigQueryToolset:
    """Wrap `config` in a `BigQueryToolset` exposing only read-only discovery and SQL tools.

    TODO:
      Return `BigQueryToolset(bigquery_tool_config=config,
      tool_filter=["list_table_ids", "get_table_info", "execute_sql", "search_catalog"])`.
    """
    raise NotImplementedError("TODO: implement build_filtered_bq_toolset() in l03_2/exercise.py")


def run_checks() -> None:
    cfg = build_readonly_bq_config(max_bytes_mb=50, max_rows=20)
    assert cfg.maximum_bytes_billed == 50 * 1024 * 1024
    toolset = build_filtered_bq_toolset(cfg)
    assert toolset is not None
    print("[OK] Lesson l03_2 exercise checks passed.")


if __name__ == "__main__":
    run_checks()
