"""End-to-end pytest suite for Bidirectional Google ADK <-> LangChain A2A Demo."""

from __future__ import annotations

from pathlib import Path
import httpx
import pytest

from adk_service.a2a_server import create_adk_a2a_app
from adk_service.agent import run_adk_coordinator_workflow
from adk_service.policy_tools import evaluate_refund_and_sla_policy
from adk_service.policy_tools import evaluate_supplier_restock_hold
from adk_service.policy_tools import set_in_process_langchain_app
from data.seed_data import ensure_database
from data.seed_data import execute_readonly_sql
from data.seed_data import get_dataset_snapshot
from langchain_service.a2a_client_tool import set_in_process_adk_app
from langchain_service.a2a_server import create_langchain_a2a_app
from langchain_service.lc_agent import run_langchain_agent
from web_ui import app as web_ui_app


def test_sqlite_seed_and_readonly_security_guard(tmp_path: Path):
  """Verifies deterministic SQLite seeding and read-only SQL injection guardrails."""
  test_db = tmp_path / "test_ecommerce.sqlite3"
  ensure_database(db_path=test_db, force_reset=True)
  snapshot = get_dataset_snapshot(db_path=test_db)

  assert len(snapshot["customers"]) == 8
  assert len(snapshot["products"]) == 6
  assert len(snapshot["orders"]) == 12
  assert len(snapshot["support_tickets"]) == 8

  # Verify mutating statements are strictly blocked
  with pytest.raises(ValueError, match="Security Guardrail"):
    execute_readonly_sql("DROP TABLE orders", db_path=test_db)

  with pytest.raises(ValueError, match="Security Guardrail"):
    execute_readonly_sql(
        "SELECT * FROM orders; DELETE FROM orders", db_path=test_db
    )


def test_adk_policy_tools():
  """Verifies ADK SLA credit calculation and supplier restock hold rules."""
  vip_ruling = evaluate_refund_and_sla_policy(
      loyalty_tier="VIP_PLATINUM",
      order_total_usd=4800.00,
      days_delayed=12,
      order_status="DELAYED",
  )
  assert vip_ruling["sla_breached"] is True
  assert vip_ruling["approved_sla_credit_usd"] == 960.00

  hold_ruling = evaluate_supplier_restock_hold(
      sku="SKU-NVX-900",
      defect_rate=0.145,
      revenue_exposed_usd=9600.00,
      supplier_id="SUP-APEX-01",
  )
  assert hold_ruling["governance_status"] == "QUARANTINE_AND_RESTOCK_FREEZE"


@pytest.mark.asyncio
async def test_bidirectional_a2a_agent_cards_and_jsonrpc():
  """Verifies both A2A Agent Cards (:8001 & :8002) and bidirectional message/send execution."""
  adk_app = create_adk_a2a_app()
  lc_app = create_langchain_a2a_app()

  async with adk_app.router.lifespan_context(adk_app):
    set_in_process_adk_app(adk_app)
    set_in_process_langchain_app(lc_app)
    try:
      # 1. Verify ADK Agent Card (:8001)
      async with httpx.AsyncClient(
          transport=httpx.ASGITransport(app=adk_app),
          base_url="http://127.0.0.1:8001",
      ) as adk_client:
        r_adk = await adk_client.get("/.well-known/agent-card.json")
        assert r_adk.status_code == 200
        assert r_adk.json()["name"] == "AdkPolicyA2aService"

      # 2. Verify LangChain Agent Card (:8002)
      async with httpx.AsyncClient(
          transport=httpx.ASGITransport(app=lc_app),
          base_url="http://127.0.0.1:8002",
      ) as lc_client:
        r_lc = await lc_client.get("/.well-known/agent-card.json")
        assert r_lc.status_code == 200
        assert r_lc.json()["name"] == "LangChainDataSpecialistAgent"

      # 3. Direction 1: Google ADK -> LangChain A2A
      res_dir1 = await run_adk_coordinator_workflow(
          "Identify all delayed VIP orders and compute SLA breach credits."
      )
      assert "ORD-5003" in res_dir1["response_text"]
      assert "$2,585.28" in res_dir1["response_text"]
      assert (
          res_dir1["a2a_outbound_trace"]["discovered_agent_name"]
          == "LangChainDataSpecialistAgent"
      )

      # 4. Direction 2: LangChain -> Google ADK A2A
      res_dir2 = await run_langchain_agent(
          "Scan SQLite for products with defect rates >= 8% and consult ADK policy agent to authorize supplier restock holds."
      )
      assert "SKU-NVX-900" in res_dir2["response_text"]
      assert "QUARANTINE_AND_RESTOCK_FREEZE" in res_dir2["response_text"]
      assert (
          res_dir2["a2a_outbound_trace"]["discovered_agent_name"]
          == "AdkPolicyA2aService"
      )

      # 5. Anti-recursion hop guard check ([A2A_HOP=1] disables further A2A calls)
      hop_res = await run_langchain_agent(
          "[A2A_HOP=1] Scan SQLite for products with defect rates >= 8% and consult ADK policy agent."
      )
      assert hop_res["allow_a2a_delegation"] is False
      assert hop_res.get("a2a_outbound_trace") is None
    finally:
      set_in_process_adk_app(None)
      set_in_process_langchain_app(None)


@pytest.mark.asyncio
async def test_web_ui_endpoints_and_no_browser_alerts():
  """Verifies FastAPI Web UI endpoints and ensures zero native browser blocking dialogs."""
  web_ui_source = (
      Path(__file__).resolve().parent.parent / "web_ui.py"
  ).read_text(encoding="utf-8")
  for forbidden in ("window.alert(", "window.confirm(", "window.prompt("):
    assert forbidden not in web_ui_source

  async with web_ui_app.router.lifespan_context(web_ui_app):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=web_ui_app),
        base_url="http://127.0.0.1:8080",
    ) as client:
      r_health = await client.get("/api/health")
      assert r_health.status_code == 200

      r_cards = await client.get("/api/agent-cards")
      assert r_cards.status_code == 200
      assert "adk_agent_card" in r_cards.json()
      assert "langchain_agent_card" in r_cards.json()

      r_data = await client.get("/api/dataset")
      assert r_data.status_code == 200
      assert len(r_data.json()["orders"]) == 12

      r_run1 = await client.post(
          "/api/run-a2a",
          json={
              "direction": "adk_to_langchain",
              "prompt": "Identify delayed VIP orders and compute SLA credits.",
          },
      )
      assert r_run1.status_code == 200
      assert "ORD-5003" in r_run1.json()["final_response"]

      r_run2 = await client.post(
          "/api/run-a2a",
          json={
              "direction": "langchain_to_adk",
              "prompt": "Scan defect rate and consult ADK policy agent for restock holds.",
          },
      )
      assert r_run2.status_code == 200
      assert "QUARANTINE_AND_RESTOCK_FREEZE" in r_run2.json()["final_response"]
