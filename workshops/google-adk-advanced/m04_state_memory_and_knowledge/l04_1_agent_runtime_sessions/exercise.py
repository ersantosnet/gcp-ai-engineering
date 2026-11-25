# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for Lesson l04_1: Agent Runtime session URIs and user-scoped filters."""

from __future__ import annotations

from typing import Any


def build_session_service_uri(project_id: str, location: str, engine_id: str) -> str:
    """Build an `agentengine://` URI for VertexAiSessionService.

    TODO:
      1. Strip whitespace from `project_id`, `location`, and `engine_id`.
      2. Raise `ValueError` if any argument is empty or if `location.lower() == "global"`
         (Agent Runtime Engines are regional, e.g., `us-central1`).
      3. Return `f"agentengine://projects/{project_id}/locations/{location}/reasoningEngines/{engine_id}"`.
    """
    raise NotImplementedError("TODO: Implement build_session_service_uri in l04_1/exercise.py")


def merge_user_filters(state: dict[str, Any], key: str, value: str) -> dict[str, Any]:
    """Return a shallow copy of `state` storing `value` under a `user:filter_<key>` key.

    TODO:
      1. Normalize `key` (strip, lowercase, replace spaces with `_`, strip any existing `user:filter_` prefix).
      2. Raise `ValueError` if normalized `key` or stripped `value` is empty.
      3. Return a new dictionary with `f"user:filter_{normalized_key}": value.strip()` merged in.
    """
    raise NotImplementedError("TODO: Implement merge_user_filters in l04_1/exercise.py")


def run_checks() -> None:
    uri = build_session_service_uri("my-project-id", "us-central1", "1234567890")
    assert uri == "agentengine://projects/my-project-id/locations/us-central1/reasoningEngines/1234567890"
    merged = merge_user_filters({}, "Region", "US")
    assert merged == {"user:filter_region": "US"}


if __name__ == "__main__":
    run_checks()
