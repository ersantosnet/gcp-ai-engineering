"""Unit and integration tests for FastAPI Web UI endpoints."""

import pytest
from fastapi.testclient import TestClient
from web_ui import app

client = TestClient(app)


def test_index_page():
    """Verify HTML index page serves successfully."""
    response = client.get("/")
    assert response.status_code == 200
    assert "Vertex AI Consumption Options Studio" in response.text


def test_api_generate():
    """Verify /api/generate endpoint returns valid ConsumptionResponse."""
    payload = {
        "prompt": "Test prompt for unit verification",
        "tier": "priority_paygo",
        "model": "gemini-2.5-flash",
    }
    response = client.post("/api/generate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["tier_requested"] == "priority_paygo"
    assert data["traffic_type"] == "ON_DEMAND_PRIORITY"
    assert data["headers_sent"]["X-Vertex-AI-LLM-Shared-Request-Type"] == "priority"
    assert data["latency_ms"] > 0


def test_api_calculate_finops():
    """Verify /api/calculate-finops returns projections and break-even calculations."""
    payload = {
        "model": "gemini-2.5-flash",
        "monthly_tokens_millions": 50.0,
        "offline_ratio": 0.35,
        "priority_ratio": 0.15,
    }
    response = client.post("/api/calculate-finops", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "monthly_projection" in data
    assert "pt_break_even" in data
    assert data["monthly_projection"]["baseline_monthly_spend_usd"] > 0
    assert data["pt_break_even"]["monthly_fixed_commitment_usd"] > 0


def test_api_simulate_traffic():
    """Verify /api/simulate-traffic returns burst comparison metrics."""
    payload = {
        "requests_count": 40,
        "contention_level": "medium",
    }
    response = client.post("/api/simulate-traffic", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["total_requests"] == 40
    assert "standard_paygo" in data
    assert "priority_paygo" in data
    assert data["priority_paygo"]["success_rate_pct"] >= data["standard_paygo"]["success_rate_pct"]
