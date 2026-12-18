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
"""Lesson 01.2 learner exercise: Bundle file classification and containment enforcement."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any


def inventory_bundle_classes(bundle_root: Path) -> dict[str, list[str]]:
    """Classify every file under `bundle_root` into OKF's 6 file classes.

    Return a dict mapping each observed class (`concept`, `non_concept`, `reserved_index`,
    `reserved_log`, `asset`, `hidden`) to sorted POSIX relative paths.
    """
    raise NotImplementedError("TODO: Walk `bundle_root` using `parse_okf_file` and `classify_bundle_file`.")


def verify_containment_boundary(bundle_root: Path, candidates: Sequence[Path]) -> dict[str, list[str]]:
    """Partition `candidates` into `allowed` and `blocked` paths using `ensure_within_bundle`.

    Return `{"allowed": [...], "blocked": [...]}` preserving string representations of inputs.
    """
    raise NotImplementedError("TODO: Call `okf_lab.paths.ensure_within_bundle` and catch `PathSecurityError`.")


def compare_default_vs_strict_validation(bundle_root: Path) -> dict[str, Any]:
    """Compare `validate_bundle(bundle_root, strict=False)` against `strict=True`.

    Return `{"default_ok": bool, "strict_ok": bool, "w120_paths": list[str]}`.
    """
    raise NotImplementedError("TODO: Run `okf_lab.validator.validate_bundle` in both modes.")


def main(argv: Sequence[str] | None = None) -> int:
    """Run learner exercise checks."""
    raise NotImplementedError("TODO: Implement Lesson 01.2 exercise functions and CLI verification.")


if __name__ == "__main__":
    raise SystemExit(main())
