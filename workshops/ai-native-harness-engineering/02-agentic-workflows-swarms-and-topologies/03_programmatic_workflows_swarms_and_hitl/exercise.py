#!/usr/bin/env python3
"""Lesson 02.3 Exercise — Programmatic `run_workflow` (`parallel`, `best_of`, `verify`), Swarms & HITL."""

from __future__ import annotations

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
    """TODO: Aggregate parallel run_workflow shard scores and verify threshold."""
    raise NotImplementedError("TODO: Compute mean score and all_passed boolean.")


def pick_best_of_n_winner(candidates: list[ModelCandidateRun], tie_margin: float = 0.015) -> str | None:
    """TODO: Return the winning candidate_id after deterministic sensor gating and flipEnabled scoring."""
    raise NotImplementedError("TODO: Delegate to evaluate_best_of_n_candidates and return winner candidate_id.")


def main() -> None:
    # Calling the unimplemented exercise stub raises NotImplementedError as expected by the test runner
    aggregate_parallel_verifier_shards([0.9, 0.95])


if __name__ == "__main__":
    main()
