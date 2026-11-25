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
"""Exercise for Lesson l02_4: Write parameterized workflow route & state assertion helpers."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any


def assert_workflow_route(events: Sequence[Any], expected_route: str) -> None:
    """Assert that `expected_route` appears in `[e.actions.route for e in events]`.

    TODO:
      Extract all non-None `e.actions.route` values from `events` and raise
      `AssertionError` if `expected_route` is not among them.
    """
    raise NotImplementedError("TODO: Implement assert_workflow_route inspecting e.actions.route.")


def assert_state_contract(state: Mapping[str, Any], expected: Mapping[str, Any]) -> None:
    """Assert every `(key, val)` in `expected` matches `state.get(key)`.

    TODO:
      Validate each expected key/value pair and raise a descriptive `AssertionError` on mismatch.
    """
    raise NotImplementedError("TODO: Implement assert_state_contract verifying state key/value parity.")


def run_checks() -> None:
    """Verify both workflow assertion helpers."""
    assert_state_contract({"audit_logged": True}, {"audit_logged": True})
    print("Exercise checks passed!")


if __name__ == "__main__":
    run_checks()
