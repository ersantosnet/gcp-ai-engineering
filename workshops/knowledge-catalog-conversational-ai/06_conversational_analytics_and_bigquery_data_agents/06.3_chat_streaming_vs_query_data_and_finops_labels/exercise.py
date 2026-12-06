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
"""Lesson 06.3 exercise: Route `Chat` (v1) vs. `QueryData` (v1beta) and summarize streams."""

from __future__ import annotations

import sys
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.ca_client import (  # noqa: E402, F401
    ALLOWED_CHAT_DATASOURCES,
    build_ca_job_labels,
    validate_query_data_engine,
)


def route_analytics_rpc(engine: str) -> str:
    """Return `'chat_v1'` for BigQuery/Looker/Studio or `'query_data_v1beta'` for the 6 operational DBs.

    Raise `ValueError` for any unsupported engine name.
    """
    raise NotImplementedError("TODO(06.3): Implement deterministic Chat v1 vs. QueryData v1beta router.")


def build_operational_query_data_request(
    project_id: str,
    location: str,
    *,
    engine: str,
    prompt: str,
    resource_spec: Mapping[str, Any],
) -> Any:
    """Construct a `geminidataanalytics_v1beta.QueryDataRequest` after validating `engine`.

    Requirements:
    - Call `validate_query_data_engine(engine)` first so BigQuery/Looker fail closed.
    - Support `'alloydb_postgresql'` (`AlloyDbReference`) and `'spanner_googlesql'` (`SpannerReference`).
    """
    raise NotImplementedError("TODO(06.3): Construct validated v1beta QueryDataRequest.")


def extract_stream_summary(messages: Iterable[Any]) -> dict[str, list[Any]]:
    """Aggregate streamed `geminidataanalytics.Message` items into texts, SQL, Vega specs, and errors."""
    raise NotImplementedError("TODO(06.3): Parse streamed v1 Message frames.")
