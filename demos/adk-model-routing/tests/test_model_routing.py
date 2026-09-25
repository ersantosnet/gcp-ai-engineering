"""End-to-end pytest suite for Google ADK Multi-Pattern Model Routing (`demos/adk-model-routing`)."""

from __future__ import annotations

from pathlib import Path
import httpx
import pytest

from adk_router_agent.agent import LLM_ROUTER
from adk_router_agent.agent import RULE_ROUTER
from adk_router_agent.agent import SEMANTIC_ROUTER
from adk_router_agent.agent import execute_routed_adk_query
from data.synthetic_queries import EVAL_BENCHMARK_QUERIES
from data.synthetic_queries import EXEMPLAR_UTTERANCES
from data.synthetic_queries import MODEL_FLASH
from data.synthetic_queries import MODEL_FLASH_LITE
from data.synthetic_queries import MODEL_PRO
from web_ui import app as web_ui_app


def test_rule_based_router_speed_and_nuance_brittleness():
  """Verifies Pattern 1 (Rule-Based) executes in < 1ms and exhibits expected keyword/length brittleness."""
  # 1. Succeeds on explicit keyword
  d1 = RULE_ROUTER.route(
      "Translate this sentence into Spanish and French: 'Order shipped'."
  )
  assert d1.selected_model == MODEL_FLASH_LITE
  assert d1.routing_latency_ms < 2.0

  # 2. Gets tricked by technical keyword inside simple sentiment label prompt
  d_tricked_kw = RULE_ROUTER.route(
      "Label this single sentence as Positive or Negative: 'I love how clean the new Python SDK code generation docs are!'"
  )
  assert d_tricked_kw.selected_model == MODEL_PRO  # False positive for Pro

  # 3. Gets tricked by short length on complex game-theory proof
  d_tricked_len = RULE_ROUTER.route(
      "Derive the Nash equilibrium for a 3-player Vickrey auction when bidders have correlated private priors."
  )
  assert d_tricked_len.selected_model == MODEL_FLASH_LITE  # False negative for Pro


def test_semantic_vector_router_live_embeddings():
  """Verifies Pattern 3 (Semantic Vector Router) builds 24x3072 live `gemini-embedding-001` vectors and routes accurately."""
  mat = SEMANTIC_ROUTER.ensure_index()
  assert mat.shape == (len(EXEMPLAR_UTTERANCES), 3072)

  queries = [item["query"] for item in EVAL_BENCHMARK_QUERIES]
  decisions = SEMANTIC_ROUTER.route_batch(queries)

  correct = sum(
      int(dec.selected_model == item["ground_truth_model"])
      for dec, item in zip(decisions, EVAL_BENCHMARK_QUERIES)
  )
  # Semantic router should achieve >= 8/9 (typically 9/9) on the benchmark
  assert correct >= 8
  for dec in decisions:
    assert dec.routing_latency_ms < 10.0
    assert dec.matched_exemplar is not None


def test_llm_based_router_nuanced_classification():
  """Verifies Pattern 2 (LLM-Based Router) accurately classifies nuanced queries that trick Rule-Based routing."""
  d_nuanced_lite = LLM_ROUTER.route(
      "Label this single sentence as Positive or Negative: 'I love how clean the new Python SDK code generation docs are!'"
  )
  assert d_nuanced_lite.selected_model == MODEL_FLASH_LITE
  assert d_nuanced_lite.routing_latency_ms > 50.0

  d_nuanced_pro = LLM_ROUTER.route(
      "Derive the Nash equilibrium for a 3-player Vickrey auction when bidders have correlated private priors."
  )
  assert d_nuanced_pro.selected_model == MODEL_PRO


@pytest.mark.asyncio
async def test_adk_routed_execution_and_web_ui():
  """Verifies ADK Runner dispatches to the routed Gemini model and tests Web UI endpoints."""
  web_ui_source = (
      Path(__file__).resolve().parent.parent / "web_ui.py"
  ).read_text(encoding="utf-8")
  for forbidden in ("window.alert(", "window.confirm(", "window.prompt("):
    assert forbidden not in web_ui_source

  res = await execute_routed_adk_query(
      "Classify sentiment as POSITIVE or NEGATIVE: 'Delivery was super fast!'",
      pattern="semantic",
      execute_generation=True,
  )
  assert res["routed_model_id"] == MODEL_FLASH_LITE
  assert "POSITIVE" in res["agent_response"].upper()

  async with web_ui_app.router.lifespan_context(web_ui_app):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=web_ui_app),
        base_url="http://127.0.0.1:8081",
    ) as client:
      r_health = await client.get("/api/health")
      assert r_health.status_code == 200
      assert r_health.json()["exemplar_matrix_shape"] == [24, 3072]

      r_cmp = await client.post(
          "/api/compare-routers",
          json={
              "query": "Summarize these meeting notes into three bullet points.",
              "active_pattern_for_adk": "semantic",
              "execute_adk_generation": False,
          },
      )
      assert r_cmp.status_code == 200
      assert (
          r_cmp.json()["decisions"]["semantic"]["selected_model"] == MODEL_FLASH
      )
