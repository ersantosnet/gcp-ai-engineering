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
"""Lesson 02.2 learner exercise: Actor schemes, trust tiers, recency, and trivial-edit rules."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from okf_lab.parser import OkfDocument


def classify_actor_samples(actors: Sequence[str]) -> dict[str, dict[str, str]]:
    """Classify each actor and compute its trust tier when acting as sole current verifier.

    Return `{actor: {"kind": ..., "tier_if_current": ...}}`.
    """
    raise NotImplementedError("TODO: Use `classify_actor` and `derive_trust_tier` from `okf_lab.trust`.")


def audit_bundle_trust_tiers(bundle_root: Path) -> dict[str, Any]:
    """Summarize trust tiers and historical (`I204`) verification counts across `bundle_root`.

    Return `{"by_tier": {"human-reviewed": [...], "machine-confirmed": [...], "unverified": [...]}, "historical_i204_concepts": [...]}`.
    """
    raise NotImplementedError("TODO: Scan `bundle_root` and inspect `partition_verifications` + `derive_trust_tier`.")


def evaluate_edit_impact(
    old_doc: OkfDocument,
    new_body: str,
    new_fm: Mapping[str, Any],
) -> dict[str, Any]:
    """Determine whether an edit must bump `generated.at` and whether doing so would demote verifications.

    Return `{"must_bump_generated_at": bool, "existing_tier": str, "requires_reverification": bool}`.
    """
    raise NotImplementedError("TODO: Combine `should_bump_generated_at` and `derive_trust_tier`.")


def main(argv: Sequence[str] | None = None) -> int:
    """Run learner exercise checks."""
    raise NotImplementedError("TODO: Implement Lesson 02.2 exercise functions and CLI verification.")


if __name__ == "__main__":
    raise SystemExit(main())
