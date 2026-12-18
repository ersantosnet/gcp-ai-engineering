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
"""Lesson 02.4 learner exercise: 4-level conflict resolution and lossless v0.2 <-> v0.3 migration."""

from __future__ import annotations

import datetime
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from okf_lab.parser import OkfDocument


def rank_competing_concepts(
    docs: Sequence[OkfDocument],
    *,
    as_of: datetime.datetime,
) -> list[str]:
    """Return concept IDs sorted by OKF v0.3 4-level conflict precedence (winner first)."""
    raise NotImplementedError("TODO: Call `okf_lab.trust.resolve_conflict(docs, as_of=as_of)`.")


def migrate_and_verify_bundle(
    source_dir: Path,
    target_dir: Path,
    *,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Detect layout, migrate `source_dir` to OKF v0.3, and validate the migrated bundle.

    Return `{"source_layout": ..., "files_processed": int, "links_rewritten": int, "preserved_keys": list[str], "validated_ok": bool | None}`.
    """
    raise NotImplementedError("TODO: Combine `detect_bundle_layout`, `migrate_v02_to_v03`, and `validate_bundle`.")


def verify_context_set_roundtrip(source_v03_dir: Path, work_dir: Path) -> dict[str, Any]:
    """Export `source_v03_dir` to a v0.2 Context Set, confirm `catalog.yaml` is NOT forged, then re-migrate to v0.3.

    Return `{"exported_files": int, "forged_catalog_yaml": bool, "remigrated_ok": bool}`.
    """
    raise NotImplementedError("TODO: Run `export_v03_to_v02_context_set`, check `catalog.yaml`, and re-migrate.")


def main(argv: Sequence[str] | None = None) -> int:
    """Run learner exercise checks."""
    raise NotImplementedError("TODO: Implement Lesson 02.4 exercise functions and CLI verification.")


if __name__ == "__main__":
    raise SystemExit(main())
