# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for Lesson l04_3: RAG corpus URI validation and overlapping document chunking."""

from __future__ import annotations


def chunk_policy_document(text: str, *, max_chars: int = 400, overlap: int = 60) -> list[str]:
    """Split a policy markdown string into overlapping character chunks.

    TODO:
      1. Validate `max_chars > 0` and `0 <= overlap < max_chars` (raise `ValueError` otherwise).
      2. Strip outer whitespace; return `[]` if text is empty.
      3. Advance by `step = max_chars - overlap` producing non-empty chunks covering the full text.
    """
    raise NotImplementedError("TODO: Implement chunk_policy_document in l04_3/exercise.py")


def validate_rag_corpus_name(corpus_uri: str) -> dict[str, str]:
    """Validate `projects/{project}/locations/{location}/ragCorpora/{corpus_id}`.

    TODO:
      1. Match exact 6-segment Vertex AI RAG corpus resource name (reject `"global"` location).
      2. Raise `ValueError` on malformed URIs or `"global"` location.
      3. Return `{"project": ..., "location": ..., "corpus_id": ...}`.
    """
    raise NotImplementedError("TODO: Implement validate_rag_corpus_name in l04_3/exercise.py")


def run_checks() -> None:
    chunks = chunk_policy_document("A" * 900, max_chars=400, overlap=50)
    assert len(chunks) == 3
    parsed = validate_rag_corpus_name("projects/my-project-id/locations/us-central1/ragCorpora/thelook-policies")
    assert parsed == {"project": "my-project-id", "location": "us-central1", "corpus_id": "thelook-policies"}


if __name__ == "__main__":
    run_checks()
