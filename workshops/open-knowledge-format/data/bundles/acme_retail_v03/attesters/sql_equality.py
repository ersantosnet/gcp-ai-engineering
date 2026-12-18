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
"""Deterministic SQL equality attester asset for the Acme Retail OKF v0.3 bundle."""

from __future__ import annotations

import datetime
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from okf_lab.attestation import AttestationVerdict, attest_sql_equality
from okf_lab.parser import OkfDocument, parse_okf_file


def attest(
    concept_path: Path,
    receipt: Mapping[str, Any],
    *,
    bq_client: Any,
    expected_project: str,
    bundle_root: Path | None = None,
    as_of: datetime.datetime | None = None,
) -> AttestationVerdict:
    """Verify a BigQuery computation receipt deterministically against its OKF contract."""
    resolved_root = (
        Path(bundle_root)
        if bundle_root is not None
        else Path(__file__).resolve().parent.parent
    )
    doc: OkfDocument = parse_okf_file(resolved_root, Path(concept_path))
    return attest_sql_equality(
        doc,
        resolved_root,
        receipt,
        bq_client=bq_client,
        expected_project=expected_project,
        as_of=as_of,
    )
