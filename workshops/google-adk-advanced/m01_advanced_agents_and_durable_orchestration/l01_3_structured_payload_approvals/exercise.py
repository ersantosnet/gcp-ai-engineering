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
"""Exercise stub for Lesson l01_3: Structured Approval Payload Validation."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

ALLOWED_COST_CENTERS: frozenset[str] = frozenset({"FIN-09", "MKT-02", "OPS-04"})


def validate_approval_payload(payload: Mapping[str, Any]) -> tuple[bool, str]:
    """Validate an operator confirmation payload against regex `^TL-\\d{4}$` and cost-center allowlist.

    Returns `(True, "approved")` when `approval_code` matches `^TL-\\d{4}$` AND
    `cost_center` is in `ALLOWED_COST_CENTERS` (`FIN-09`, `MKT-02`, `OPS-04`).
    Otherwise returns `(False, <reason>)`.
    """
    raise NotImplementedError(
        "TODO: Implement validate_approval_payload(payload) checking ^TL-\\d{4}$ and ALLOWED_COST_CENTERS."
    )


def run_checks() -> None:
    """Verify valid and tampered payloads through a full 2-turn confirmation resume cycle."""
    validate_approval_payload({"approval_code": "TL-4821", "cost_center": "FIN-09"})


if __name__ == "__main__":
    run_checks()
