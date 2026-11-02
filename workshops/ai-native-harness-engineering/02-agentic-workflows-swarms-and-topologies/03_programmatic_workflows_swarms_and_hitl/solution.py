#!/usr/bin/env python3
"""Lesson 02.3 Reference Solution — Programmatic `run_workflow` (`parallel`, `best_of`, `verify`), Swarms & HITL."""

from __future__ import annotations

import json
from pathlib import Path
import sys

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from shared_harness_lab import (
    ModelCandidateRun,
    compound_reliability,
    compute_pareto_frontier,
    evaluate_best_of_n_candidates,
    simulate_prefix_cache_turns,
)


def aggregate_parallel_verifier_shards(shard_scores: list[float], pass_threshold: float = 0.85) -> dict:
    mean_val = round(sum(shard_scores) / max(len(shard_scores), 1), 4)
    return {"mean_score": mean_val, "all_passed": all(s >= pass_threshold for s in shard_scores)}


def pick_best_of_n_winner(candidates: list[ModelCandidateRun], tie_margin: float = 0.015) -> str | None:
    evaluation = evaluate_best_of_n_candidates(candidates, tie_margin=tie_margin)
    winner = evaluation.get("winner")
    return winner["candidate_id"] if winner else None


def main() -> None:
    res = aggregate_parallel_verifier_shards([0.9, 0.95])
    assert res is not None and res["all_passed"] is True
    winner_id = pick_best_of_n_winner(
        [
            ModelCandidateRun("c_broken", "gemini-3.5-flash-lite", "subagent_branch_race", "branch", False, True, 400, 0.001, 0.99, 0.99),
            ModelCandidateRun("c_flash", "gemini-3.8-flash", "subagent_branch_race", "branch", True, True, 850, 0.004, 0.93, 0.94),
            ModelCandidateRun("c_pro", "gemini-4-argon", "subagent_branch_race", "branch", True, True, 2100, 0.022, 0.94, 0.94),
        ],
        tie_margin=0.015,
    )
    assert winner_id == "c_flash"
    print(f"[PASS] Solution 02.3 verified: {json.dumps({**res, 'best_of_n_winner': winner_id}, default=str)[:200]}")


if __name__ == "__main__":
    main()
