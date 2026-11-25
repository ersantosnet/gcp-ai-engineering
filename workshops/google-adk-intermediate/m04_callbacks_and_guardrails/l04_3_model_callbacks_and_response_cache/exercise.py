# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for l04_3_model_callbacks_and_response_cache."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any


def build_local_cache_callback(
    cache: Mapping[str, str], *, max_chars: int = 1000
) -> Callable[..., Any]:
    """Return a `before_model_callback` enforcing `max_chars` and exact-match caching.

    Requirements:
      1. Extract the latest user text from `llm_request.contents`.
      2. If `len(text) > max_chars`, set `callback_context.state["prompt_blocked"] = True`
         and return an `LlmResponse` explaining the character limit.
      3. If `text.strip().lower()` is in `cache`, increment `local_cache_hits` in state
         and return a cached `LlmResponse`.
      4. Otherwise increment `local_cache_misses` and return `None`.
    """
    raise NotImplementedError("TODO: Implement build_local_cache_callback(cache, max_chars=1000).")


def run_checks() -> None:
    """Verify learner model callback."""
    build_local_cache_callback({"thelook sla": "Max 100 MB per query."})


if __name__ == "__main__":
    run_checks()
