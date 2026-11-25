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
"""Exercise stub for Lesson l01_2: Cross-Process Durable Workflow Resumption."""

from __future__ import annotations

from typing import Any


async def resume_durable_workflow(
    db_url: str,
    invocation_id: str,
    interrupt_id: str,
    decision: str,
    *,
    user_id: str = "dataops_lead",
    session_id: str = "exercise_s1",
) -> dict[str, Any]:
    """Instantiate a fresh `DatabaseSessionService` + `Runner` on `db_url` and resume `invocation_id`.

    Must send `FunctionResponse(id=interrupt_id, name="adk_request_input", response={"result": decision})`
    handling both `"APPROVE"` and `"REJECT"`, dispose the DB engine cleanly, and return
    `{"final_text": ..., "state": ..., "authors": ...}`.
    """
    raise NotImplementedError(
        "TODO: Implement resume_durable_workflow(db_url, invocation_id, interrupt_id, decision)."
    )


def run_checks() -> None:
    """Verify APPROVE and REJECT cross-process resumption."""
    raise NotImplementedError(
        "TODO: Implement resume_durable_workflow and verify APPROVE/REJECT branches."
    )


if __name__ == "__main__":
    run_checks()
