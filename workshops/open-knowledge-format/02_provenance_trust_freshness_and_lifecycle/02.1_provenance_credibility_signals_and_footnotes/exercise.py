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
"""Lesson 02.1 learner exercise: Provenance signals, upstream drift, and footnote alignment."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from okf_lab.parser import OkfDocument


def extract_provenance_signals(doc: OkfDocument) -> dict[str, Any]:
    """Extract objective credibility signals and upstream drift flags from an `OkfDocument`.

    Expected keys:
      - `generated_by`: `str | None`
      - `source_count`: `int`
      - `daily_usage_rate`: `float` (`usage_count / max(1, window_days)`, or `0.0` if absent)
      - `upstream_drift`: `bool` (`True` if any `source.last_modified > generated.at`)
    """
    raise NotImplementedError("TODO: Inspect `generated`, `usage_window`, and `sources[]` with `parse_rfc3339`.")


def verify_footnote_source_alignment(doc: OkfDocument) -> dict[str, Any]:
    """Verify inline `[^id]` references match footnote definitions and declared `sources[].id`.

    Return `{"aligned": bool, "missing_definitions": list[str], "unbacked_citations": list[str]}`.
    """
    raise NotImplementedError("TODO: Compare inline footnotes, footnote definitions, and `sources[].id`.")


def audit_bundle_provenance(bundle_root: Path) -> dict[str, Any]:
    """Audit all concepts in `bundle_root` for sources, drift, and footnote alignment.

    Return `{"concepts_audited": int, "all_footnotes_aligned": bool, "drifted_concepts": list[str]}`.
    """
    raise NotImplementedError("TODO: Scan `bundle_root` and aggregate provenance audits across concepts.")


def main(argv: Sequence[str] | None = None) -> int:
    """Run learner exercise checks."""
    raise NotImplementedError("TODO: Implement Lesson 02.1 exercise functions and CLI verification.")


if __name__ == "__main__":
    raise SystemExit(main())
