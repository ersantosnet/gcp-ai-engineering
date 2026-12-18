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
"""Lesson 07.4 learner capstone starter stubs verified by `07.4/grade.py` (100 points)."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.config import OkfConfig  # noqa: E402


def build_capstone_tools(cfg: OkfConfig) -> list[Any]:
    """Return read-only `BigQueryToolset(WriteMode.BLOCKED)` + `@functools.wraps` OKF tools.

    Requirements (`R1`, `R4`):
      - Reject `cfg.max_bytes_billed < MIN_BYTES_BILLED` (50 MiB).
      - Construct `BigQueryToolset` with `WriteMode.BLOCKED` and `maximum_bytes_billed=cfg.max_bytes_billed`.
      - Wrap OKF scanner, inspector, MCP allowlist, and `verify_sql_attestation` with `@functools.wraps`
        so `FunctionTool(fn)._get_declaration().parameters_json_schema["properties"]` preserves typed schemas.
    """
    raise NotImplementedError(
        "TODO: Build read-only BigQueryToolset(WriteMode.BLOCKED) and @functools.wraps OKF tools."
    )


def build_capstone_workflow(
    cfg: OkfConfig,
    *,
    model: Any | None = None,
    dlp_client: Any | None = None,
    ma_client: Any | None = None,
) -> Any:
    """Return an ADK 2.15 `Workflow` with >= 3 direct `LlmAgent` edges and fail-closed callbacks.

    Requirements (`R1`, `R2`, `R3`):
      - Use `google.adk.workflow.Workflow` and `START` with direct `LlmAgent` edges (zero deprecated wrappers).
      - Keep Stage 1 read-only (zero `BigQueryToolset`).
      - Register Layer 1 `before_tool_callback` (`0 B`) and Layer 2->3 `after_tool_callback` on Stage 2.
    """
    raise NotImplementedError(
        "TODO: Assemble the 3-stage ADK 2.15 Workflow with Layer 1 before_tool and DLP->Model Armor after_tool hooks."
    )


def screen_capstone_turn(
    prompt: Any,
    tool_output: Any,
    cfg: OkfConfig,
    *,
    dlp_client: Any | None = None,
    ma_client: Any | None = None,
) -> dict[str, Any]:
    """Screen `prompt` and non-`dict` `tool_output` strictly in order: Cloud DLP v2 -> Model Armor REP.

    Requirements (`R3`):
      - Execute Cloud DLP v2 strictly before Regional Model Armor REP (`dlp_seq < ma_seq`).
      - Deterministically serialize Pydantic v2 models / dataclasses before DLP redaction.
      - Fail closed (`allowed=False`) on `MATCH_FOUND`, `FAILURE`, `PARTIAL`, or any client exception.
    """
    raise NotImplementedError(
        "TODO: Call `okf_lab.safety.screen_text_dlp_then_model_armor` for prompt and tool_output."
    )


def verify_attested_metric(
    receipt: Mapping[str, Any],
    *,
    bq_client: Any,
    expected_project: str,
) -> dict[str, Any]:
    """Verify `receipt` deterministically against `computations/gross-margin-period.md`.

    Requirements (`R4`):
      - Re-read authoritative BigQuery job via `okf_lab.attestation.attest_sql_equality`.
      - Return `{"ok": bool, "value": ... | None, "reason": str, "stale_warning": str | None}`.
      - Strictly suppress `"value"` to `None` whenever `ok` is `False`.
    """
    raise NotImplementedError(
        "TODO: Parse `computations/gross-margin-period.md` and run `attest_sql_equality` fail-closed."
    )


def run_capstone(
    prompt: str,
    cfg: OkfConfig,
    *,
    offline: bool = True,
    owner_tag: str = "capstone_okf",
    ledger_path: Path | None = None,
    dlp_client: Any | None = None,
    ma_client: Any | None = None,
    bq_client: Any | None = None,
    sql_candidate: str | None = None,
    concept_status: str = "stable",
    **kw: Any,
) -> dict[str, Any]:
    """Wire ADK `InMemoryRunner`, Layer 1-3 safety, attestation, and owner-scoped ledger teardown.

    Requirements (`R2`, `R5`):
      - Enforce Layer 1 Trust/SQL Gate (`0 B` billed) before running tools or models.
      - Instantiate real `google.adk.runners.InMemoryRunner` and execute the 3-stage `Workflow`.
      - Tear down `owner_tag` ledger entries via `okf_lab.teardown.teardown_owner` to `0` active.
      - Return dict containing `allowed`, `runner_class`, `agent_events`,
        `teardown_remaining_active`, `bytes_billed`, and `workflow_name`.
    """
    raise NotImplementedError(
        "TODO: Wire InMemoryRunner, Layer 1-3 gates, attestation, and owner-scoped teardown."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Run capstone learner exercise checks."""
    raise NotImplementedError(
        "TODO: Implement all 5 capstone functions and run `grade.py --offline --target exercise`."
    )


if __name__ == "__main__":
    raise SystemExit(main())
