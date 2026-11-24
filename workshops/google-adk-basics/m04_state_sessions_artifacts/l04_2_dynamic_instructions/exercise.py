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
"""Lesson l04_2 Exercise — Dynamic InstructionProvider with `context.session.id` and GCS Policy."""

from __future__ import annotations

from google.adk.agents.readonly_context import ReadonlyContext


def format_turn_instruction(context: ReadonlyContext, policy_text: str) -> str:
    """TODO 1: Build a dynamic instruction string from `ReadonlyContext` and GCS `policy_text`.

    Requirements:
      - Access the session ID via `context.session.id` (never `context.session_id`).
      - Read `analyst_tier` from `context.state` defaulting to `"Standard"`.
      - Include `session_id`, `analyst_tier`, and `policy_text` in the returned prompt.
      - Raise `ValueError` if `policy_text.strip()` is empty.
    """
    raise NotImplementedError("TODO 1: Implement format_turn_instruction(context, policy_text).")


def run_checks() -> None:
    """Run exercise verification checks (raises NotImplementedError until implemented)."""
    format_turn_instruction(None, "")  # type: ignore[arg-type]


if __name__ == "__main__":
    run_checks()
