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
"""Lesson 04.1 exercise: Inspect `Attested Computation` contracts and enforce runtime allowlists."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.attestation import (  # noqa: E402, F401
    EXECUTION_PERMITTED_RUNTIMES,
    INSPECT_ONLY_RUNTIMES,
    AttestationError,
    execute_attested_bq,
    extract_computation_block,
)
from okf_lab.config import OkfConfig, load_config  # noqa: E402, F401
from okf_lab.parser import parse_okf_file  # noqa: E402, F401

ACME_BUNDLE = WORKSHOP_ROOT / "data" / "bundles" / "acme_retail_v03"


def inspect_computation_contract(
    bundle_root: Path = ACME_BUNDLE,
    concept_rel_path: str = "computations/gross-margin-period.md",
) -> dict[str, Any]:
    """Parse an `Attested Computation` file and return runtime, parameter names, and attester readiness."""
    raise NotImplementedError("TODO(04.1): Implement inspect_computation_contract.")


def audit_runtime_execution_policy(runtime_name: str) -> str:
    """Return `'executable'`, `'inspect_only'`, or `'unsupported'` for `runtime_name`."""
    raise NotImplementedError("TODO(04.1): Implement audit_runtime_execution_policy.")


def verify_python_runtime_refusal(cfg: OkfConfig | None = None) -> bool:
    """Create a temporary `runtime: python` contract and prove `execute_attested_bq` raises `AttestationError`."""
    raise NotImplementedError("TODO(04.1): Implement verify_python_runtime_refusal.")


if __name__ == "__main__":
    inspect_computation_contract(ACME_BUNDLE, "computations/gross-margin-period.md")
