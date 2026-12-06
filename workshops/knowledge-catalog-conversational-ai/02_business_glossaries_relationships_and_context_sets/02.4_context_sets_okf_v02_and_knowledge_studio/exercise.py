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
"""Lesson 02.4 learner exercise: OKF v0.2 parity, staleness & Knowledge Studio compliance gate."""

from __future__ import annotations

import datetime
from pathlib import Path


def check_manifest_parity_readonly(bundle_dir: Path) -> dict[str, list[str]]:
    """Compare entries listed in tool-managed `catalog.yaml` vs `.md` files on disk (read-only).

    Return `{'missing_on_disk': [...], 'unlisted_in_manifest': [...]}` sorted alphabetically.
    Never modify `catalog.yaml`.
    """
    raise NotImplementedError("Reuse `check_catalog_yaml_readonly` to verify manifest parity.")


def find_expiring_okf_docs(
    bundle_dir: Path,
    *,
    as_of: datetime.date,
    warn_within_days: int = 30,
) -> list[tuple[str, str]]:
    """Return sorted `(relative_path, stale_after)` pairs expiring within `warn_within_days` or already stale."""
    raise NotImplementedError("Scan OKF v0.2 bundle frontmatter for expiring/stale documents.")


def can_enable_knowledge_studio(
    *,
    requires_cmek: bool,
    requires_vpc_sc: bool,
    requires_drz: bool,
) -> tuple[bool, list[str]]:
    """Gate Preview Knowledge Studio usage: currently lacks CMEK, VPC-SC, and DRZ support.

    Return `(allowed, blocking_requirements)`.
    """
    raise NotImplementedError("Implement Preview Knowledge Studio compliance check.")
