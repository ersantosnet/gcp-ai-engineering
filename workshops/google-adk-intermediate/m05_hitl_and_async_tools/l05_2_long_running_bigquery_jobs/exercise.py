# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for l05_2_long_running_bigquery_jobs."""

from __future__ import annotations

from typing import Any


def build_lro_resume_content(
    lro_call_id: str, tool_name: str, job_id: str, rows: list[dict[str, Any]]
) -> Any:
    """Build the Turn-2 `types.Content` delivering completed BigQuery job rows to ADK.

    Requirements:
      - Return `types.Content(role="user", parts=[types.Part(function_response=...)])`.
      - Match `id=lro_call_id` and `name=tool_name`.
      - Include `{"status": "DONE", "job_id": job_id, "rows": rows}` in `response`.
    """
    raise NotImplementedError(
        "TODO: Implement build_lro_resume_content(lro_call_id, tool_name, job_id, rows)."
    )


def run_checks() -> None:
    """Verify learner LRO resume helper."""
    build_lro_resume_content("call-1", "start_bigquery_kpi_job", "job-1", [])


if __name__ == "__main__":
    run_checks()
