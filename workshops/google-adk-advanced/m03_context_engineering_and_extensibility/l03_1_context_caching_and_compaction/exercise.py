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
"""Exercise stub for Lesson l03_1: Context Cache Savings & PT Burndown Estimator."""

from __future__ import annotations

from typing import Any


def estimate_context_cache_savings(
    prompt_tokens: int,
    cached_tokens: int,
    turns: int,
    model: str = "gemini-3.8-flash",
) -> dict[str, Any]:
    """Compute multi-turn PayGo USD savings and PT cached-token burndown using `adk_lab.usage`.

    Must return a dict with:
      - `uncached_usd`: total PayGo USD if 0 tokens were cached across all `turns`
      - `cached_usd`: total PayGo USD with Turn 1 uncached and Turns 2..N caching `cached_tokens`
      - `savings_pct`: percentage PayGo savings `(1 - cached_usd / uncached_usd) * 100`
      - `pt_effective_input_tokens_per_hit`: effective PT burndown tokens per cached hit turn
        (`10:1` / `0.1` for Gemini 3.x vs `20:1` / `0.05` for Gemini 4 via `compute_pt_burndown_tokens`)
    """
    raise NotImplementedError(
        "TODO: Implement estimate_context_cache_savings(prompt_tokens, cached_tokens, turns, model)."
    )


def run_checks() -> None:
    """Verify PayGo cache discount, PT burndown ratios, and zero-fabrication compaction."""
    estimate_context_cache_savings(10_000, 8_000, turns=10, model="gemini-3.8-flash")


if __name__ == "__main__":
    run_checks()
