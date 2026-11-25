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
"""Exercise for Lesson l02_2: Selective RetryConfig exceptions filter & timeout."""

from __future__ import annotations

from google.adk.workflow import Workflow


def build_selective_retry_workflow(error_type: str = "connection") -> Workflow:
    """Build a Workflow with RetryConfig(max_attempts=3, initial_delay=0.01, jitter=0.0, exceptions=[ConnectionError]).

    TODO:
      1. Decorate a node with `RetryConfig(max_attempts=3, initial_delay=0.01, jitter=0.0, exceptions=[ConnectionError])`
         and `timeout=0.5`.
      2. On attempt 1, raise `ConnectionError` when `error_type == "connection"` (retried and succeeds on attempt 2)
         or raise `ValueError` when `error_type == "value"` (NOT retried — fails immediately on attempt 1).
      3. Return the `Workflow`.
    """
    raise NotImplementedError("TODO: Implement selective RetryConfig filtering ConnectionError vs ValueError.")


def run_checks() -> None:
    """Verify the selective RetryConfig Workflow."""
    wf = build_selective_retry_workflow("connection")
    assert isinstance(wf, Workflow), f"Expected Workflow, got {type(wf)}"
    print("Exercise checks passed!")


if __name__ == "__main__":
    run_checks()
