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
"""Lesson 07.1 learner exercise: Spotlighting, Layer 1 Trust Gate, and fail-closed DLP -> Model Armor."""

from __future__ import annotations

import sys
from collections.abc import Collection, Sequence
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.config import OkfConfig  # noqa: E402


def quarantine_okf_snippet(raw_text: str, *, source_label: str = "external_okf") -> dict[str, Any]:
    """Wrap untrusted OKF text with spotlighting delimiters and verify tag neutralization.

    Expected keys:
      - `wrapped`: output of `okf_lab.safety.spotlight_untrusted_text`
      - `escaped_inner_close`: `bool` confirming `SPOTLIGHT_CLOSE` does not appear inside body
      - `source_label`: normalized source label
    """
    raise NotImplementedError(
        "TODO: Call `okf_lab.safety.spotlight_untrusted_text` and verify delimiter neutralization."
    )


def enforce_layer1_policy(
    *,
    concept_status: str,
    trust_tier: str,
    sql: str | None = None,
    allowed_projects: Collection[str] | None = None,
    require_attested: bool = False,
    attested_ok: bool | None = None,
) -> dict[str, Any]:
    """Run Layer 1 Trust & SQL Gate (`0 B` billed) and return a structured policy verdict.

    Expected keys: `allowed`, `stage`, `bytes_billed` (`0`), `reason`.
    """
    raise NotImplementedError(
        "TODO: Delegate to `okf_lab.safety.check_trust_gate` and return a zero-byte policy summary."
    )


def screen_structured_turn(
    prompt: Any,
    tool_output: Any,
    cfg: OkfConfig,
    *,
    dlp_client: Any | None = None,
    ma_client: Any | None = None,
) -> dict[str, Any]:
    """Screen `prompt` and non-`dict` `tool_output` strictly in order: Cloud DLP v2 -> Model Armor REP.

    Must fail closed (`allowed=False`) on `MATCH_FOUND`, `FAILURE`, `PARTIAL`, or any client exception.
    """
    raise NotImplementedError(
        "TODO: Screen both `prompt` and `tool_output` with `screen_text_dlp_then_model_armor`."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Run Lesson 07.1 learner exercise verification."""
    raise NotImplementedError("TODO: Implement Lesson 07.1 safety functions and CLI self-check.")


if __name__ == "__main__":
    raise SystemExit(main())
