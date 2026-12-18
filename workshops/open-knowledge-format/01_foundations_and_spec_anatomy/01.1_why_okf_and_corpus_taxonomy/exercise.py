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
"""Lesson 01.1 learner exercise: OKF v0.3 open taxonomy and minimal concept authoring."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any


def summarize_corpus_taxonomy(bundle_root: Path) -> dict[str, Any]:
    """Return concept counts grouped by open `type` plus character footprint stats.

    Expected keys:
      - `concept_count`: total number of concept documents
      - `types`: sorted `dict[str, int]` mapping each `type` to its count
      - `has_attested_computation`: `bool` indicating whether `Attested Computation` appears
      - `total_concept_chars`: sum of `entry.char_len` across concepts
    """
    raise NotImplementedError("TODO: Use `okf_lab.scanner.scan_bundle` to summarize open concept types.")


def build_minimal_concept_doc(
    concept_type: str,
    title: str,
    body: str,
    *,
    extra_fields: Mapping[str, Any] | None = None,
) -> str:
    """Serialize a minimal valid OKF v0.3 concept document requiring only a non-empty `type`.

    Raise `ValueError` if `concept_type` is empty/whitespace. Preserve any `extra_fields`
    (including `x-<producer>-<name>` keys) via `okf_lab.parser.dump_okf_document`.
    """
    raise NotImplementedError("TODO: Validate `concept_type` and emit YAML 1.2 frontmatter + body.")


def audit_open_type_compatibility(bundle_root: Path, custom_types: Sequence[str]) -> dict[str, Any]:
    """Verify that custom domain `type` strings parse as `concept` without validation errors.

    Build temporary concept documents inside a `tempfile.TemporaryDirectory()`, validate them
    with `okf_lab.validator.validate_bundle`, and return `{"tested": [...], "all_valid": bool}`.
    """
    raise NotImplementedError("TODO: Confirm unknown `type` values validate cleanly in OKF v0.3.")


def main(argv: Sequence[str] | None = None) -> int:
    """Run learner exercise checks."""
    raise NotImplementedError("TODO: Implement Lesson 01.1 exercise functions and CLI verification.")


if __name__ == "__main__":
    raise SystemExit(main())
