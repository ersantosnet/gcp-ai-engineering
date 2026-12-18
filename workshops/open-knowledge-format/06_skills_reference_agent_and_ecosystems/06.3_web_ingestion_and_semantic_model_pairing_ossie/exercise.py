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
"""Lesson 06.3 exercise: IP SSRF boundary checks, Apache Ossie Stage 1+2 pairing, and bounded semantic queries."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from okf_lab.attestation import verify_ossie_model_hash  # noqa: E402, F401
from okf_lab.web_fetcher import SsrfBlockedError, validate_ip_is_global  # noqa: E402, F401

OSSIE_SAMPLE_DIR = WORKSHOP_ROOT / "data" / "ossie_model_sample"


def audit_ip_ssrf_boundaries(ip_literals: Sequence[str]) -> dict[str, bool]:
    """Return `{ip: True}` for global IPs and `{ip: False}` when `validate_ip_is_global` raises `SsrfBlockedError`."""
    raise NotImplementedError("TODO(06.3): Implement audit_ip_ssrf_boundaries.")


def verify_paired_ossie_concept(
    concept_path: Path = OSSIE_SAMPLE_DIR / "gross-margin-ossie.md",
    ossie_dir: Path = OSSIE_SAMPLE_DIR,
) -> dict[str, Any]:
    """Verify Stage 1 `verify_ossie_model_hash()` (`hmac.compare_digest`) and Stage 2 metric/dimension alignment."""
    raise NotImplementedError("TODO(06.3): Implement verify_paired_ossie_concept.")


def validate_semantic_query_request(
    concept_fm: Mapping[str, Any],
    *,
    metric: str,
    requested_dimensions: Sequence[str],
) -> dict[str, Any]:
    """Fail closed (`ValueError`) if `metric` or any dimension falls outside the OKF Stage 2 contract."""
    raise NotImplementedError("TODO(06.3): Implement validate_semantic_query_request.")


if __name__ == "__main__":
    audit_ip_ssrf_boundaries(["93.184.216.34", "100.64.0.1", "::ffff:169.254.169.254"])
