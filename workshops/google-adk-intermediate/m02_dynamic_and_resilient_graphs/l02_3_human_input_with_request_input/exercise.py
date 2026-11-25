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
"""Exercise for Lesson l02_3: Enforce a 500 MB ceiling after RequestInput resume."""

from __future__ import annotations

from google.adk.apps import App


def build_capped_approval_app(max_allowed_mb: int = 500) -> App:
    """Build a resumable App that rejects approvals whose `max_mb > max_allowed_mb`.

    TODO:
      1. Define a `@node(rerun_on_resume=True)` gate returning `RequestInput` on Turn 1.
      2. On Turn 2 resume, route `"approved"` ONLY when `approved is True and max_mb <= max_allowed_mb`,
         otherwise route `"rejected"` even if `approved=True`.
      3. Wrap the Workflow in `App(..., resumability_config=ResumabilityConfig(is_resumable=True))`.
    """
    raise NotImplementedError("TODO: Implement resumable RequestInput App enforcing max_allowed_mb <= 500.")


def run_checks() -> None:
    """Verify the capped RequestInput App."""
    target_app = build_capped_approval_app(max_allowed_mb=500)
    assert isinstance(target_app, App), f"Expected App, got {type(target_app)}"
    print("Exercise checks passed!")


if __name__ == "__main__":
    run_checks()
