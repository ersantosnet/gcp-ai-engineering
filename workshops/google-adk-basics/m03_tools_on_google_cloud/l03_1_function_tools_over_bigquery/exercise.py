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
"""Learner exercise for Lesson l03_1: Typed Function Tools over BigQuery."""

from __future__ import annotations

from typing import Any

from google.adk.agents import LlmAgent


def validate_query_guardrails(limit: int, max_bytes_billed: int) -> dict[str, Any]:
    """Validate `limit` (1..20) and `max_bytes_billed` (>= 10_485_760) for a BigQuery tool.

    TODO:
      1. Return `{"status": "error", "error": ...}` if `not 1 <= limit <= 20`.
      2. Return `{"status": "error", "error": ...}` if `max_bytes_billed < 10_485_760`.
      3. Return `{"status": "ok", "limit": limit, "max_bytes_billed": max_bytes_billed}` otherwise.
    """
    raise NotImplementedError("TODO: implement validate_query_guardrails() in l03_1/exercise.py")


def build_thelook_function_agent(tool_fn: Any) -> LlmAgent:
    """Create an `LlmAgent` exposing `tool_fn` for TheLook BigQuery revenue lookups.

    TODO:
      Return an `LlmAgent(name="thelook_bigquery_function_agent", model="gemini-3.8-flash",
      tools=[tool_fn], ...)` with a concise instruction directing the model to invoke the tool.
    """
    raise NotImplementedError("TODO: implement build_thelook_function_agent() in l03_1/exercise.py")


def run_checks() -> None:
    assert validate_query_guardrails(5, 50 * 1024 * 1024)["status"] == "ok"
    assert validate_query_guardrails(0, 50 * 1024 * 1024)["status"] == "error"
    assert validate_query_guardrails(5, 1_000)["status"] == "error"
    print("[OK] Lesson l03_1 exercise checks passed.")


if __name__ == "__main__":
    run_checks()
