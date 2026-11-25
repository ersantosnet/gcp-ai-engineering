# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Reference solution for Lesson l04_3: RAG corpus URI validation and overlapping document chunking."""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Sequence

from adk_lab.offline import activate_offline_mode, is_offline_mode

_RAG_CORPUS_RE = re.compile(
    r"^projects/(?P<project>[a-z][a-z0-9-]{4,28}[a-z0-9])/locations/(?P<location>[a-z0-9-]+)/ragCorpora/(?P<corpus_id>[A-Za-z0-9_-]+)$"
)


def chunk_policy_document(text: str, *, max_chars: int = 400, overlap: int = 60) -> list[str]:
    """Split `text` into overlapping windows of at most `max_chars` characters."""
    if max_chars <= 0:
        raise ValueError("max_chars must be positive.")
    if overlap < 0 or overlap >= max_chars:
        raise ValueError("overlap must satisfy 0 <= overlap < max_chars.")
    cleaned = text.strip()
    if not cleaned:
        return []
    step = max_chars - overlap
    chunks: list[str] = []
    start = 0
    while start < len(cleaned):
        end = min(len(cleaned), start + max_chars)
        chunks.append(cleaned[start:end])
        if end >= len(cleaned):
            break
        start += step
    return chunks


def validate_rag_corpus_name(corpus_uri: str) -> dict[str, str]:
    """Validate and parse a regional Vertex AI RAG Engine corpus resource name."""
    match = _RAG_CORPUS_RE.fullmatch(corpus_uri.strip())
    if not match:
        raise ValueError(f"Invalid Vertex AI RAG corpus URI: {corpus_uri!r}")
    parts = match.groupdict()
    if parts["location"].lower() == "global":
        raise ValueError("Vertex AI RAG Engine corpora require a concrete region (e.g., us-central1), not 'global'.")
    return parts


def run_checks(offline: bool = True) -> None:
    chunks = chunk_policy_document("Policy text " * 90, max_chars=400, overlap=60)
    assert len(chunks) >= 3 and all(len(c) <= 400 for c in chunks)
    parsed = validate_rag_corpus_name("projects/my-project-id/locations/us-central1/ragCorpora/thelook-policies")
    assert parsed["location"] == "us-central1" and parsed["corpus_id"] == "thelook-policies"
    try:
        validate_rag_corpus_name("projects/my-project-id/locations/global/ragCorpora/bad")
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for global RAG corpus location.")
    mode_tag = "[offline]" if offline else "[checked]"
    print(f"{mode_tag} l04_3 solution checks passed: {len(chunks)} chunks, corpus={parsed['corpus_id']}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify l04_3 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministic offline checks.")
    args = parser.parse_args(list(argv) if argv is not None else None)
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    activate_offline_mode(True)
    run_checks(offline=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
