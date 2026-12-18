#!/usr/bin/env python3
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
"""Thin CLI wrapper delegating `okf-bundle-author` validation directly to `okf_lab.validator.main`."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

WORKSHOP_ROOT: Path = Path(__file__).resolve().parents[3]


def _ensure_workshop_on_path() -> None:
    root_str = str(WORKSHOP_ROOT)
    if root_str not in sys.path:
        sys.path.insert(0, root_str)


def main(argv: Sequence[str] | None = None) -> int:
    """Delegate bundle validation directly to `okf_lab.validator.main`."""
    _ensure_workshop_on_path()
    from okf_lab.validator import main as validator_main

    return int(validator_main(argv))


if __name__ == "__main__":
    sys.exit(main())
