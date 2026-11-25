# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""6-stage demo for Lesson l04_3: VertexAiRagRetrieval over the TheLook policy corpus."""

from __future__ import annotations

import os
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo

if __package__:
    from .agent import RAG_CORPUS, root_agent
else:
    from agent import RAG_CORPUS, root_agent

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_DIR = LESSON_DIR.parent.parent
POLICIES_DIR = WORKSHOP_DIR / "data" / "thelook_policies"
OWNER_TAG = "l04_3_rag_engine"
PROMPTS = (
    "What is the TheLook return window, and when is supervisor approval required for a refund?",
)
_TOKEN_RE = re.compile(r"[a-z0-9]+")


def search_local_thelook_policies(
    query: str,
    *,
    top_k: int = 3,
    vector_distance_threshold: float = 0.85,
) -> dict[str, Any]:
    """Deterministically retrieve grounded passages from `data/thelook_policies/` for offline mode."""
    query_tokens = set(_TOKEN_RE.findall(query.lower()))
    scored: list[tuple[float, dict[str, Any]]] = []
    for md_file in sorted(POLICIES_DIR.glob("*.md")):
        for raw_para in md_file.read_text(encoding="utf-8").split("\n\n"):
            para = raw_para.strip()
            if len(para) < 25 or para.startswith("#"):
                continue
            para_tokens = set(_TOKEN_RE.findall(para.lower()))
            if not query_tokens or not para_tokens:
                continue
            overlap = len(query_tokens & para_tokens) / max(1, len(query_tokens))
            distance = round(1.0 - overlap, 4)
            if distance <= vector_distance_threshold:
                scored.append(
                    (
                        distance,
                        {
                            "source": md_file.name,
                            "distance": distance,
                            "excerpt": f"[offline] {para[:280]}",
                        },
                    )
                )
    scored.sort(key=lambda item: item[0])
    matches = [entry for _, entry in scored[: max(1, top_k)]]
    if not matches:
        return {
            "mode": "[offline]",
            "matches": [],
            "message": f"[offline] No grounded policy passages matched threshold {vector_distance_threshold}",
        }
    return {"mode": "[offline]", "matches": matches, "count": len(matches)}


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Return offline file-grounded agent or live VertexAiRagRetrieval agent."""
    if offline:
        return root_agent.model_copy(update={"tools": [search_local_thelook_policies]}, deep=True)
    corpus = os.getenv("VERTEX_RAG_CORPUS", "").strip() or RAG_CORPUS
    if not corpus or "my-project-id" in corpus:
        print(
            "[ERROR] VERTEX_RAG_CORPUS is unset or uses a placeholder project. "
            "Upload data/thelook_policies/*.md via workshops/google-adk-advanced/infra/README.md, "
            "create a regional RAG corpus, and export VERTEX_RAG_CORPUS=projects/<proj>/locations/<region>/ragCorpora/<id>.",
            file=sys.stderr,
        )
        raise SystemExit(2)
    return root_agent.model_copy(deep=True)


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Demonstrate overly strict `vector_distance_threshold=0.01` dropping valid grounded passages."""
    prefix = "[offline] " if offline else "[live] "
    res = search_local_thelook_policies(
        "return window supervisor approval refund threshold",
        vector_distance_threshold=0.01,
    )
    assert res["matches"] == [], f"Expected 0 matches at strict threshold 0.01, got {res}"
    return f"{prefix}Break-It PASS: strict threshold=0.01 returned 0 passages ({res['message']})."


def main(argv: Sequence[str] | None = None) -> int:
    run_lesson_demo(
        lesson_name="l04_3_rag_engine_grounding",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=PROMPTS,
        owner_tag=OWNER_TAG,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=sys.argv[1:] if argv is None else list(argv),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
