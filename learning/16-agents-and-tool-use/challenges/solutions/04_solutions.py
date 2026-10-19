"""Folder 16 · Notebook 04 — reference solutions to the two challenges.

Run from `learning/`:
    uv run python 16-agents-and-tool-use/challenges/solutions/04_solutions.py

- Challenge 1: Straggler-tolerant parallel fan-out with individual worker deadlines and partial aggregation.
- Challenge 2: Dynamic router confidence gate escalating low-certainty classifications to human triage.
"""

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

import learnkit  # noqa: I001
import matplotlib

matplotlib.use("Agg")
rng = learnkit.setup()


# =====================================================================
# Challenge 1: Straggler-Tolerant Parallel Fan-Out
# =====================================================================
def run_straggler_tolerant_fanout(
    tasks: dict[str, Any],
    timeout_s: float = 0.08,
) -> dict[str, Any]:
    """Execute workers concurrently and aggregate available results within timeout_s, dropping stragglers."""
    completed_results = {}
    dropped_stragglers = []

    def worker_wrapper(name: str, fn_and_args: tuple[Any, dict[str, Any]]) -> tuple[str, Any]:
        fn, args = fn_and_args
        return name, fn(**args)

    with ThreadPoolExecutor(max_workers=len(tasks)) as pool:
        futures = {pool.submit(worker_wrapper, name, pair): name for name, pair in tasks.items()}
        try:
            for fut in as_completed(futures, timeout=timeout_s):
                try:
                    name, res = fut.result()
                    completed_results[name] = res
                except Exception as e:
                    completed_results[futures[fut]] = {"error": str(e)}
        except TimeoutError:
            # Deadline passed: identify stragglers
            pass

    for fut, name in futures.items():
        if name not in completed_results:
            dropped_stragglers.append(name)
            fut.cancel()

    # JoinNode partial verdict
    verdict = "PARTIAL_AUDIT_PASSED" if "security" in completed_results else "AUDIT_INSUFFICIENT"
    return {
        "verdict": verdict,
        "completed": completed_results,
        "dropped_stragglers": dropped_stragglers,
        "total_workers": len(tasks),
    }


# =====================================================================
# Challenge 2: Dynamic Router Confidence Gate
# =====================================================================
class ConfidenceGatedRouter:
    """Classifies user queries with confidence scores; escalates to human review when below threshold."""

    def __init__(self, confidence_threshold: float = 0.60) -> None:
        self.confidence_threshold = confidence_threshold
        self.keyword_weights: dict[str, list[str]] = {
            "database": ["spanner", "sql", "table", "index", "query", "database", "deadlock"],
            "billing": ["invoice", "credit", "charge", "refund", "billing", "cost", "pricing"],
            "security": ["iam", "cve", "vulnerability", "encryption", "firewall", "permission"],
        }

    def route_query(self, query: str) -> dict[str, Any]:
        cleaned = re.sub(r"[^\w\s]", " ", query.lower())
        tokens = set(cleaned.split())
        scores = {}
        for category, kws in self.keyword_weights.items():
            matches = sum(1 for kw in kws if kw in tokens)
            scores[category] = matches

        total_matches = sum(scores.values())
        if total_matches == 0:
            return {
                "route": "HUMAN_TRIAGE_ESCALATION",
                "top_category": None,
                "confidence": 0.0,
                "escalated": True,
                "reason": "Zero keyword matches in known specialist domains.",
            }

        probs = {cat: count / total_matches for cat, count in scores.items()}
        top_cat, top_prob = max(probs.items(), key=lambda item: item[1])

        if top_prob < self.confidence_threshold:
            return {
                "route": "HUMAN_TRIAGE_ESCALATION",
                "top_category": top_cat,
                "confidence": round(top_prob, 3),
                "escalated": True,
                "reason": f"Top category '{top_cat}' probability {top_prob:.2f} is below threshold {self.confidence_threshold:.2f}.",
            }

        return {
            "route": f"specialist_{top_cat}",
            "top_category": top_cat,
            "confidence": round(top_prob, 3),
            "escalated": False,
        }


def main() -> None:
    print("Testing Challenge 1: Straggler-Tolerant Fan-Out...")

    def fast_auditor(scope: str) -> dict[str, str]:
        time.sleep(0.02)
        return {"scope": scope, "status": "APPROVED"}

    def hanging_auditor(scope: str) -> dict[str, str]:
        time.sleep(0.30)
        return {"scope": scope, "status": "APPROVED"}

    task_spec = {
        "security": (fast_auditor, {"scope": "iam_and_vpc"}),
        "finops": (fast_auditor, {"scope": "commitments"}),
        "straggler_sre": (hanging_auditor, {"scope": "deep_slo"}),
    }

    fanout_res = run_straggler_tolerant_fanout(task_spec, timeout_s=0.08)
    assert "security" in fanout_res["completed"]
    assert "finops" in fanout_res["completed"]
    assert "straggler_sre" in fanout_res["dropped_stragglers"]
    assert fanout_res["verdict"] == "PARTIAL_AUDIT_PASSED"
    print(f"✅ Challenge 1 Passed: Completed={list(fanout_res['completed'].keys())}, Dropped={fanout_res['dropped_stragglers']}")

    print("Testing Challenge 2: Confidence-Gated Router...")
    router = ConfidenceGatedRouter(confidence_threshold=0.60)

    # Clear high-confidence database query
    res_clear = router.route_query("Please analyze the index and slow SQL query on Spanner table.")
    assert not res_clear["escalated"]
    assert res_clear["route"] == "specialist_database"
    assert res_clear["confidence"] >= 0.60

    # Ambiguous mixed query: "Spanner database invoice charge security" (1 match db, 2 match billing, 1 match security -> 2/4 = 0.50 < 0.60)
    res_ambiguous = router.route_query("Check the Spanner invoice charge security permission.")
    assert res_ambiguous["escalated"]
    assert res_ambiguous["route"] == "HUMAN_TRIAGE_ESCALATION"

    # Completely unclassifiable query
    res_gibberish = router.route_query("The quick brown fox jumps over the lazy dog.")
    assert res_gibberish["escalated"]
    assert res_gibberish["confidence"] == 0.0

    print(f"✅ Challenge 2 Passed: Clear routed to {res_clear['route']}, ambiguous routed to {res_ambiguous['route']}.")
    print(json.dumps({"challenge_1": "PASS", "challenge_2": "PASS"}, indent=2))


if __name__ == "__main__":
    main()
