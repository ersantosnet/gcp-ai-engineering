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
"""Lesson 07.3 learner exercise: Separated ADK 2.15 packages, schema checks, and Workflow execution."""

from __future__ import annotations

import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.config import OkfConfig  # noqa: E402


def audit_adk_package_boundaries() -> dict[str, bool]:
    """Verify privilege boundaries across all 4 packages under `adk_agents/`.

    Expected keys:
      - `navigator_zero_bq`: `bundle_navigator` holds zero `BigQueryToolset` instances
      - `analyst_write_blocked`: `attested_analyst` configures `WriteMode.BLOCKED` and `>= 50 MiB`
      - `enricher_dry_run_default`: `plan_enrichment_write` defaults to `dry_run=True`
      - `workflow_direct_llm_edges`: `okf_capstone_workflow` has `>= 3` direct `LlmAgent` edges
    """
    raise NotImplementedError(
        "TODO: Import all 4 `adk_agents.*` packages and verify least-privilege boundaries."
    )


def verify_tool_schema_preservation(tools: Sequence[Callable[..., Any]]) -> dict[str, list[str]]:
    """Inspect `FunctionTool(fn)._get_declaration().parameters_json_schema` for wrapped tools.

    Raise `AssertionError` if any tool loses its original function name or leaks `args`/`kwargs`.
    Return `{decl.name: sorted(property_names)}`.
    """
    raise NotImplementedError(
        "TODO: Check `FunctionTool(fn)._get_declaration().parameters_json_schema['properties']`."
    )


def run_scripted_workflow_trace(
    prompt: str,
    cfg: OkfConfig,
    *,
    model: Any,
    dlp_client: Any | None = None,
    ma_client: Any | None = None,
) -> dict[str, Any]:
    """Build `okf_capstone_workflow` with `model` and execute it through `InMemoryRunner`."""
    raise NotImplementedError(
        "TODO: Build the 3-stage `Workflow` and execute `InMemoryRunner(node=wf, app_name=...).run_debug(...)`."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 07.3 learner exercise verification."""
    raise NotImplementedError("TODO: Implement Lesson 07.3 ADK Workflow consumer functions.")


if __name__ == "__main__":
    raise SystemExit(main())
