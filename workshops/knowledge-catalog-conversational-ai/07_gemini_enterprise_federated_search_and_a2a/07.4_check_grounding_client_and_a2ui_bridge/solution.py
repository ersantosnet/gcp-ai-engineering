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
"""Lesson 07.4 reference solution: `FactChunk`s, keyword-only `CheckGroundingClient`, A2UI card."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from google.adk.integrations.discovery_engine import (  # noqa: E402
    CheckGroundingClient,
    FactChunk,
    GroundingLimits,
    GroundingResult,
    GroundingStatus,
)
from kc_ai_lab.config import load_config  # noqa: E402
from kc_ai_lab.datasets import load_glossary_seed  # noqa: E402
from kc_ai_lab.preflight import KcAiPreflightError, verify_gcp_preflight  # noqa: E402


def glossary_to_fact_chunks(
    glossary_seed: Mapping[str, Any],
    *,
    max_facts: int = 200,
) -> list[FactChunk]:
    """Convert `data/glossary_seed.json` terms into `FactChunk` objects (`1 <= max_facts <= 200`)."""
    if isinstance(max_facts, bool) or not (1 <= max_facts <= 200):
        raise ValueError(f"`max_facts` must be between 1 and 200, got {max_facts!r}.")
    chunks: list[FactChunk] = []
    for term in glossary_seed.get("terms", ()):
        if len(chunks) >= max_facts:
            break
        chunks.append(
            FactChunk(
                text=f"{term['display_name']}: {term['description']}",
                title=str(term["display_name"]),
                attributes={"term_id": str(term.get("term_id", ""))},
            )
        )
    return chunks


def build_grounding_client(
    project_id: str | None,
    *,
    location: str = "global",
    citation_threshold: float = 0.6,
    max_facts: int = 200,
) -> CheckGroundingClient:
    """Instantiate `CheckGroundingClient` strictly with keyword arguments and `GroundingLimits`."""
    if not (0.0 <= citation_threshold <= 1.0):
        raise ValueError(f"`citation_threshold` must be in [0.0, 1.0], got {citation_threshold!r}.")
    if isinstance(max_facts, bool) or not (1 <= max_facts <= 200):
        raise ValueError(f"`max_facts` must be between 1 and 200, got {max_facts!r}.")
    return CheckGroundingClient(
        project_id=project_id,
        location=location,
        grounding_config="default_grounding_config",
        citation_threshold=citation_threshold,
        enable_claim_level_score=True,
        limits=GroundingLimits(max_facts=max_facts),
    )


def build_a2ui_grounding_card(
    answer_text: str,
    result: GroundingResult,
    *,
    schema_version: str = "0.9",
    citation_threshold: float = 0.6,
) -> dict[str, Any]:
    """Build a declarative A2UI (`'0.8'` or `'0.9'`) dict from a `GroundingResult`."""
    if schema_version not in {"0.8", "0.9"}:
        raise ValueError(f"Unsupported A2UI schema_version: {schema_version!r}")
    verified = (
        result.status is GroundingStatus.OK
        and result.support_score is not None
        and result.support_score >= citation_threshold
    )
    return {
        "a2uiVersion": schema_version,
        "verified": verified,
        "status": result.status.value,
        "supportScore": result.support_score,
        "numFactsEvaluated": result.num_facts_evaluated,
        "components": [
            {
                "id": "grounding-badge",
                "type": "Badge",
                "props": {
                    "label": "VERIFIED" if verified else f"UNVERIFIED ({result.status.value})",
                    "severity": "success" if verified else "warning",
                },
            },
            {
                "id": "grounding-answer",
                "type": "Text",
                "props": {"content": answer_text, "format": "plain"},
            },
        ],
    }


def _verify_solution(project_id: str) -> dict[str, Any]:
    chunks = glossary_to_fact_chunks(load_glossary_seed(), max_facts=200)
    assert len(chunks) == 7
    client = build_grounding_client(project_id, location="global", citation_threshold=0.6, max_facts=200)
    assert client is not None
    ok_res = GroundingResult(
        status=GroundingStatus.OK,
        num_facts_evaluated=len(chunks),
        support_score=0.92,
        num_claims=2,
    )
    skipped_res = GroundingResult(status=GroundingStatus.SKIPPED_NO_FACTS, num_facts_evaluated=0)
    card_ok = build_a2ui_grounding_card("Certified answer.", ok_res, schema_version="0.9")
    card_skip = build_a2ui_grounding_card("Uncited answer.", skipped_res, schema_version="0.8")
    assert card_ok["verified"] is True and card_skip["verified"] is False
    return {
        "fact_chunks": len(chunks),
        "card_v09_verified": card_ok["verified"],
        "card_v08_skipped_verified": card_skip["verified"],
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-plan", action="store_true", help="Print plan and exit 0.")
    parser.add_argument("--dry-run", action="store_true", help="Run offline verification and exit 0.")
    args = parser.parse_args(argv)

    if args.print_plan or args.dry_run:
        cfg = load_config()
        proj = cfg.project_id if cfg.is_valid_project else "example-project"
        print(json.dumps({"lesson": "07.4_solution", **_verify_solution(proj)}, indent=2))
        return 0

    try:
        cfg = verify_gcp_preflight(check_live_apis=True)
    except KcAiPreflightError as exc:
        print(f"Pre-flight check failed: {exc}", file=sys.stderr)
        return 2

    print(
        json.dumps(
            {
                "lesson": "07.4_solution",
                "project": cfg.masked_project_id,
                **_verify_solution(cfg.project_id),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
