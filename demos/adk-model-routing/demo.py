"""One-Command Google ADK Multi-Pattern Model Routing Demo & Benchmark (`demo.py`).

What this script demonstrates:
  1. Initializes the 3-tier Google ADK specialist agents (`gemini-2.5-flash-lite`,
     `gemini-2.5-flash`, `gemini-2.5-pro`) and pre-warms the `24 x 3072` Semantic
     Vector Index using live `gemini-embedding-001`.
  2. Runs **One Concrete End-to-End ADK Example of Each of the 3 Routing Patterns**:
     - Example 1: **Rule-Based Router (`< 1ms`)**       -> `GeminiFlashLiteAgent` (`gemini-2.5-flash-lite`)
     - Example 2: **LLM-Based Router (`500ms+`)**       -> `GeminiProAgent` (`gemini-2.5-pro`)
     - Example 3: **Semantic Vector Router (`~5ms`)**   -> `GeminiFlashAgent` (`gemini-2.5-flash`)
  3. Runs the **9-Query Synthetic Evaluation Benchmark** comparing **Rule-Based**,
     **LLM-Based**, and **Semantic Vector Routing** on Accuracy (%), Latency (ms),
     and Token Cost Savings (%) vs. a single-model `gemini-2.5-pro` baseline.
"""

from __future__ import annotations

import asyncio
import warnings

warnings.filterwarnings("ignore", message=r".*automatic function calling.*")

from adk_router_agent.agent import LLM_ROUTER
from adk_router_agent.agent import RULE_ROUTER
from adk_router_agent.agent import SEMANTIC_ROUTER
from adk_router_agent.agent import execute_routed_adk_query
from data.synthetic_queries import EVAL_BENCHMARK_QUERIES
from data.synthetic_queries import FEATURED_THREE_PATTERN_EXAMPLES
from data.synthetic_queries import MODEL_PRO
from data.synthetic_queries import MODEL_TIER_SPECS


async def run_benchmark_suite() -> dict:
  """Runs all 9 synthetic benchmark queries across Rule-Based, LLM-Based, and Semantic routers."""
  SEMANTIC_ROUTER.ensure_index()
  queries = [q["query"] for q in EVAL_BENCHMARK_QUERIES]
  sem_decisions = SEMANTIC_ROUTER.route_batch(queries)

  rows = []
  stats = {
      "rule_based": {"correct": 0, "latencies": [], "costs": []},
      "llm_based": {"correct": 0, "latencies": [], "costs": []},
      "semantic": {"correct": 0, "latencies": [], "costs": []},
  }

  for idx, item in enumerate(EVAL_BENCHMARK_QUERIES):
    gt = item["ground_truth_model"]
    d_rule = RULE_ROUTER.route(item["query"])
    d_llm = LLM_ROUTER.route(item["query"])
    d_sem = sem_decisions[idx]

    for key, dec in (
        ("rule_based", d_rule),
        ("llm_based", d_llm),
        ("semantic", d_sem),
    ):
      is_ok = dec.selected_model == gt
      stats[key]["correct"] += int(is_ok)
      stats[key]["latencies"].append(dec.routing_latency_ms)
      stats[key]["costs"].append(dec.cost_per_1m_tokens_usd)

    rows.append(
        {
            "id": item["id"],
            "difficulty": item["difficulty"],
            "query": item["query"],
            "ground_truth_model": gt,
            "rule_based": d_rule.model_dump(),
            "llm_based": d_llm.model_dump(),
            "semantic": d_sem.model_dump(),
        }
    )

  pro_cost = MODEL_TIER_SPECS[MODEL_PRO]["cost_per_1m_tokens_usd"]
  total = len(EVAL_BENCHMARK_QUERIES)
  summary = {}
  for key, st in stats.items():
    avg_cost = sum(st["costs"]) / total
    summary[key] = {
        "accuracy_pct": round((st["correct"] / total) * 100.0, 1),
        "correct_count": st["correct"],
        "total_count": total,
        "avg_latency_ms": round(sum(st["latencies"]) / total, 2),
        "avg_cost_per_1m_usd": round(avg_cost, 4),
        "cost_savings_vs_pro_pct": round(
            (1.0 - (avg_cost / pro_cost)) * 100.0, 1
        ),
    }

  return {"rows": rows, "summary": summary}


async def main() -> None:
  print("=" * 94)
  print("🧭 Google ADK Model Routing Demo — Rule-Based vs. LLM-Based vs. Semantic (`gemini-embedding-001`)")
  print("=" * 94)

  print("\n[Step 1] 📊 Gemini Model Tiers & Reference Task Alignment:")
  for m_id, spec in MODEL_TIER_SPECS.items():
    print(
        f"  • {spec['display_name']:<22} (`{m_id:<21}`) | {spec['task_focus']:<42} | ${spec['cost_per_1m_tokens_usd']:.3f} / 1M tokens"
    )

  mat = SEMANTIC_ROUTER.ensure_index()
  print(
      f"\n[Step 2] 🧠 Pre-Warmed Semantic Vector Router Index (`gemini-embedding-001`):"
      f"\n  • Embedded {mat.shape[0]} exemplar utterances into {mat.shape[1]}-dimensional L2-normalized vectors "
      f"in {SEMANTIC_ROUTER._index_build_latency_ms:.0f}ms."
  )

  # ===========================================================================
  # Part 1: One Concrete ADK Example of Each of the 3 Routing Patterns
  # ===========================================================================
  print("\n" + "=" * 94)
  print("🚀 PART 1: One Concrete End-to-End ADK Example for Each of the 3 Routing Patterns")
  print("=" * 94)

  for idx, ex in enumerate(FEATURED_THREE_PATTERN_EXAMPLES, start=1):
    print(f"\n─── Example {idx}: {ex['pattern_title']} ───")
    print(f"👤 Incoming Query: \"{ex['query']}\"")
    print(f"💡 Why this pattern: {ex['teaching_point']}")

    res = await execute_routed_adk_query(
        ex["query"], pattern=ex["pattern_id"], execute_generation=True
    )
    dec = res["decision"]
    print(
        f"🎯 Router Decision:  Selected `{dec['selected_model']}` ({dec['display_name']}) "
        f"via `{res['adk_agent_name']}`"
    )
    print(
        f"⏱️  Routing Latency:  {dec['routing_latency_ms']:.2f} ms | Confidence/Similarity: {dec['confidence']:.3f} "
        f"| Cost Savings vs Pro: {dec['cost_savings_vs_pro_pct']}%"
    )
    print(f"🔎 Router Rationale: {dec['rationale']}")
    if dec.get("matched_exemplar"):
      print(f"📌 Matched Exemplar: \"{dec['matched_exemplar']}\"")
    snippet = res["agent_response"].strip().replace("\n", " ")
    print(f"🤖 Live ADK Response ({res['routed_model_id']}): {snippet[:220]}...")

  # ===========================================================================
  # Part 2: 9-Query Synthetic Evaluation Benchmark Across All 3 Patterns
  # ===========================================================================
  print("\n" + "=" * 94)
  print("📈 PART 2: 9-Query Synthetic Benchmark (Standard + Nuanced Queries Across All 3 Patterns)")
  print("=" * 94)

  bench = await run_benchmark_suite()
  print(
      f"\n{'ID':<4} | {'Difficulty':<27} | {'Ground Truth':<21} | {'Rule-Based (<1ms)':<23} | {'LLM-Based (500ms+)':<23} | {'Semantic (~5ms)'}"
  )
  print("-" * 126)
  for r in bench["rows"]:
    gt = r["ground_truth_model"]
    rb = r["rule_based"]["selected_model"]
    lb = r["llm_based"]["selected_model"]
    sb = r["semantic"]["selected_model"]
    m_rb = "✅" if rb == gt else "❌"
    m_lb = "✅" if lb == gt else "❌"
    m_sb = "✅" if sb == gt else "❌"
    print(
        f"{r['id']:<4} | {r['difficulty']:<27} | {gt:<21} | {m_rb} {rb:<20} | {m_lb} {lb:<20} | {m_sb} {sb} (sim={r['semantic']['confidence']:.2f})"
    )

  s = bench["summary"]
  print("\n" + "=" * 94)
  print("🏆 EXECUTIVE BENCHMARK SUMMARY (Rule-Based vs. LLM-Based vs. Semantic Vector Router)")
  print("=" * 94)
  for pat_key, label in (
      ("rule_based", "1. Rule-Based Router (< 1ms)"),
      ("llm_based", "2. LLM-Based Router (500ms+)"),
      ("semantic", "3. Semantic Vector Router (~5ms) [RECOMMENDED]"),
  ):
    st = s[pat_key]
    print(
        f"  • {label:<48} -> Accuracy: {st['correct_count']}/{st['total_count']} ({st['accuracy_pct']:>5.1f}%) | "
        f"Avg Routing Speed: {st['avg_latency_ms']:>6.2f} ms | Blended Cost Savings vs Pro: {st['cost_savings_vs_pro_pct']}%"
    )
  print("=" * 94)
  print("💡 Tip: Run `uv run python web_ui.py` to launch the Side-by-Side Model Routing Web UI on http://localhost:8081")


if __name__ == "__main__":
  asyncio.run(main())
