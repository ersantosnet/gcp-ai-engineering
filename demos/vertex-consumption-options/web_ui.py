"""FastAPI Interactive Web UI for Vertex AI Consumption Options (`web_ui.py`).

Provides a full visual dashboard on 127.0.0.1:8082 with:
1. Option Inspector & Prompt Dispatcher (Live headers & traffic_type telemetry)
2. Traffic Spiking & 429 Resilience Simulator (Standard vs Priority under contention)
3. Interactive FinOps ROI & Provisioned Throughput Break-Even Calculator
4. Asynchronous Batch Inference Job Tracker

Enforces Rule 04: Zero native browser dialogs (uses custom toasts & badges).
"""

from __future__ import annotations

import os
import random
import time
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
import uvicorn

from consumption_client import (
    ConsumptionRequest,
    ConsumptionResponse,
    ConsumptionTier,
    VertexConsumptionClient,
)
from consumption_router import (
    EnterpriseConsumptionRouter,
    LatencyTolerance,
    WorkloadCriticality,
    WorkloadMetadata,
)
from finops_calculator import (
    calculate_monthly_finops,
    calculate_pt_break_even,
    compare_all_tiers_for_request,
)

app = FastAPI(
    title="Vertex AI & Gemini Enterprise Consumption Options",
    description="Interactive FinOps & Traffic Management Dashboard",
    version="1.0.0",
)

client = VertexConsumptionClient(mock_mode=True)
router = EnterpriseConsumptionRouter(client=client)


# ============================================================================
# Request / Response Schemas
# ============================================================================

class GenerateApiRequest(BaseModel):
    prompt: str
    tier: ConsumptionTier
    model: str = "gemini-2.5-flash"


class FinOpsApiRequest(BaseModel):
    model: str = "gemini-2.5-flash"
    monthly_tokens_millions: float = 50.0
    offline_ratio: float = 0.30
    priority_ratio: float = 0.15


class TrafficSimulationRequest(BaseModel):
    requests_count: int = 50
    contention_level: str = "medium"  # low, medium, high


# ============================================================================
# API Endpoints
# ============================================================================

@app.post("/api/generate")
def api_generate(req: GenerateApiRequest) -> ConsumptionResponse:
    """Executes a request through the specified consumption tier."""
    consumption_req = ConsumptionRequest(
        prompt=req.prompt,
        tier=req.tier,
        model=req.model,
    )
    return client.generate(consumption_req)


@app.post("/api/calculate-finops")
def api_calculate_finops(req: FinOpsApiRequest) -> Dict[str, Any]:
    """Calculates FinOps projections and PT break-even thresholds."""
    monthly = calculate_monthly_finops(
        model=req.model,
        monthly_tokens_millions=req.monthly_tokens_millions,
        offline_ratio=req.offline_ratio,
        priority_ratio=req.priority_ratio,
    )
    pt_break_even = calculate_pt_break_even(model=req.model, term="1-year")
    return {
        "monthly_projection": monthly,
        "pt_break_even": pt_break_even,
    }


@app.post("/api/simulate-traffic")
def api_simulate_traffic(req: TrafficSimulationRequest) -> Dict[str, Any]:
    """Simulates high contention spiking traffic comparing Standard PayGo vs Priority PayGo."""
    count = min(100, max(10, req.requests_count))
    
    # Contention throttle rate on Standard
    throttle_rates = {"low": 0.10, "medium": 0.30, "high": 0.55}
    base_throttle = throttle_rates.get(req.contention_level.lower(), 0.30)

    standard_success = 0
    standard_throttled = 0
    priority_success = 0
    priority_throttled = 0

    for _ in range(count):
        # Standard PayGo experiences 429s during contention
        if random.random() < base_throttle:
            standard_throttled += 1
        else:
            standard_success += 1

        # Priority PayGo is protected with 99.5% SLO
        if random.random() < 0.01:
            priority_throttled += 1
        else:
            priority_success += 1

    return {
        "total_requests": count,
        "contention_level": req.contention_level,
        "standard_paygo": {
            "success": standard_success,
            "throttled_429": standard_throttled,
            "success_rate_pct": round((standard_success / count) * 100, 1),
            "effective_tier": "ON_DEMAND",
        },
        "priority_paygo": {
            "success": priority_success,
            "throttled_429": priority_throttled,
            "success_rate_pct": round((priority_success / count) * 100, 1),
            "effective_tier": "ON_DEMAND_PRIORITY",
        },
        "insight": (
            f"Under {req.contention_level} contention, Priority PayGo achieved "
            f"{round((priority_success / count) * 100, 1)}% success vs "
            f"{round((standard_success / count) * 100, 1)}% on Standard PayGo."
        ),
    }


# ============================================================================
# Single-Page Web Dashboard (Zero Native Alerts, Rule 04 Compliant)
# ============================================================================

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Vertex AI Consumption Options Studio</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;600&display=swap" rel="stylesheet">
  <style>
    :root {
      --bg: #0f172a;
      --card-bg: #1e293b;
      --border: #334155;
      --primary: #38bdf8;
      --primary-hover: #0ea5e9;
      --success: #10b981;
      --warning: #f59e0b;
      --danger: #ef4444;
      --text: #f8fafc;
      --text-muted: #94a3b8;
      --code-bg: #090d16;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: 'Inter', sans-serif;
      background-color: var(--bg);
      color: var(--text);
      line-height: 1.5;
      padding: 24px;
    }
    .header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 24px;
      padding-bottom: 16px;
      border-bottom: 1px solid var(--border);
    }
    .title-group h1 { font-size: 24px; font-weight: 700; color: #fff; }
    .title-group p { font-size: 14px; color: var(--text-muted); margin-top: 4px; }
    .badge {
      display: inline-block;
      padding: 4px 10px;
      border-radius: 9999px;
      font-size: 12px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.05em;
    }
    .badge-pt { background: rgba(56, 189, 248, 0.15); color: #38bdf8; border: 1px solid #38bdf8; }
    .badge-prio { background: rgba(245, 158, 11, 0.15); color: #f59e0b; border: 1px solid #f59e0b; }
    .badge-flex { background: rgba(16, 185, 129, 0.15); color: #10b981; border: 1px solid #10b981; }
    .badge-std { background: rgba(148, 163, 184, 0.15); color: #94a3b8; border: 1px solid #94a3b8; }
    
    .nav-tabs {
      display: flex;
      gap: 12px;
      margin-bottom: 24px;
    }
    .tab-btn {
      background: var(--card-bg);
      border: 1px solid var(--border);
      color: var(--text-muted);
      padding: 10px 20px;
      border-radius: 8px;
      cursor: pointer;
      font-weight: 600;
      font-size: 14px;
      transition: all 0.2s;
    }
    .tab-btn.active {
      background: var(--primary);
      color: #0f172a;
      border-color: var(--primary);
    }
    .tab-content { display: none; }
    .tab-content.active { display: block; }

    .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 24px; }
    .card {
      background: var(--card-bg);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 20px;
    }
    .card h2 { font-size: 18px; margin-bottom: 16px; font-weight: 600; }
    
    .form-group { margin-bottom: 16px; }
    label { display: block; font-size: 13px; font-weight: 500; color: var(--text-muted); margin-bottom: 6px; }
    select, textarea, input {
      width: 100%;
      background: var(--code-bg);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 10px 12px;
      color: #fff;
      font-family: inherit;
      font-size: 14px;
    }
    textarea { resize: vertical; min-height: 100px; font-family: 'JetBrains Mono', monospace; font-size: 13px; }
    
    .btn {
      background: var(--primary);
      color: #0f172a;
      border: none;
      border-radius: 8px;
      padding: 10px 20px;
      font-weight: 600;
      cursor: pointer;
      transition: background 0.2s;
    }
    .btn:hover { background: var(--primary-hover); }
    .sample-chips { display: flex; gap: 8px; margin-top: 8px; flex-wrap: wrap; }
    .chip {
      background: rgba(255,255,255,0.05);
      border: 1px solid var(--border);
      padding: 4px 10px;
      border-radius: 6px;
      font-size: 12px;
      color: var(--text-muted);
      cursor: pointer;
    }
    .chip:hover { border-color: var(--primary); color: #fff; }

    pre {
      background: var(--code-bg);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 14px;
      font-family: 'JetBrains Mono', monospace;
      font-size: 12px;
      color: #38bdf8;
      overflow-x: auto;
      white-space: pre-wrap;
    }

    .telemetry-row {
      display: flex;
      justify-content: space-between;
      padding: 8px 0;
      border-bottom: 1px solid rgba(255,255,255,0.05);
      font-size: 13px;
    }
    .telemetry-row span:first-child { color: var(--text-muted); }
    .telemetry-row span:last-child { font-weight: 600; }

    /* Toast Notification (Rule 04 Compliant) */
    #toast-container {
      position: fixed;
      bottom: 24px;
      right: 24px;
      z-index: 1000;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .toast {
      background: #1e293b;
      border-left: 4px solid var(--primary);
      box-shadow: 0 10px 15px -3px rgba(0,0,0,0.5);
      padding: 12px 16px;
      border-radius: 6px;
      font-size: 13px;
      color: #fff;
      min-width: 280px;
      animation: slideIn 0.2s ease-out;
    }
    .toast.success { border-color: var(--success); }
    .toast.warning { border-color: var(--warning); }
    @keyframes slideIn { from { transform: translateX(100%); } to { transform: translateX(0); } }
  </style>
</head>
<body>

  <div class="header">
    <div class="title-group">
      <h1>Vertex AI Consumption Options Studio</h1>
      <p>Interactive testing, 429 throttling simulation, and FinOps break-even calculator</p>
    </div>
    <div>
      <span class="badge badge-pt">Provisioned</span>
      <span class="badge badge-prio">Priority</span>
      <span class="badge badge-std">Standard</span>
      <span class="badge badge-flex">Flex (-50%)</span>
    </div>
  </div>

  <div class="nav-tabs">
    <button class="tab-btn active" onclick="switchTab('inspector')">1. Option Inspector & Playground</button>
    <button class="tab-btn" onclick="switchTab('simulator')">2. Spiking & 429 Simulator</button>
    <button class="tab-btn" onclick="switchTab('finops')">3. FinOps ROI & PT Break-Even</button>
  </div>

  <!-- TAB 1: OPTION INSPECTOR -->
  <div id="tab-inspector" class="tab-content active">
    <div class="grid-2">
      <div class="card">
        <h2>Dispatch Request</h2>
        <div class="form-group">
          <label>Consumption Tier</label>
          <select id="req-tier">
            <option value="standard_paygo">Standard PayGo (1.0x Baseline)</option>
            <option value="priority_paygo">Priority PayGo (1.8x Premium, High Precedence)</option>
            <option value="flex_paygo">Flex PayGo (0.5x / 50% Discount, Sheddable)</option>
            <option value="provisioned_throughput">Provisioned Throughput (Dedicated GSU Capacity)</option>
          </select>
        </div>
        <div class="form-group">
          <label>Target Model</label>
          <select id="req-model">
            <option value="gemini-2.5-flash">Gemini 2.5 Flash (Balanced Default)</option>
            <option value="gemini-2.5-pro">Gemini 2.5 Pro (Deep Reasoning)</option>
            <option value="gemini-2.5-flash-lite">Gemini 2.5 Flash-Lite (High Volume / Low Cost)</option>
          </select>
        </div>
        <div class="form-group">
          <label>Prompt</label>
          <textarea id="req-prompt">Authenticate user order #77192 and verify PCI-DSS payment compliance.</textarea>
          <div class="sample-chips">
            <span class="chip" onclick="setPrompt('Authenticate user order #77192 and verify PCI-DSS payment compliance.', 'priority_paygo')">VIP Checkout (Priority)</span>
            <span class="chip" onclick="setPrompt('Translate 5,000 product descriptions into Spanish and Portuguese.', 'flex_paygo')">Bulk Translation (Flex)</span>
            <span class="chip" onclick="setPrompt('What is the capital of Australia?', 'standard_paygo')">Simple Q&A (Standard)</span>
          </div>
        </div>
        <button class="btn" onclick="sendGenerate()">Execute Request</button>
      </div>

      <div class="card">
        <h2>Response & Telemetry</h2>
        <div class="telemetry-row"><span>Status</span><span id="tel-status" style="color: var(--success)">Ready</span></div>
        <div class="telemetry-row"><span>Traffic Type (Response Metadata)</span><span id="tel-traffic-type">-</span></div>
        <div class="telemetry-row"><span>Latency</span><span id="tel-latency">-</span></div>
        <div class="telemetry-row"><span>Token Usage</span><span id="tel-tokens">-</span></div>
        <div class="telemetry-row"><span>Estimated Request Cost</span><span id="tel-cost" style="color: var(--primary)">-</span></div>
        
        <label style="margin-top: 14px;">Headers Injected by SDK</label>
        <pre id="tel-headers">{}</pre>
        
        <label style="margin-top: 14px;">Model Output</label>
        <pre id="tel-output" style="color: #fff;">Response text will appear here...</pre>
      </div>
    </div>
  </div>

  <!-- TAB 2: TRAFFIC SPICING SIMULATOR -->
  <div id="tab-simulator" class="tab-content">
    <div class="grid-2">
      <div class="card">
        <h2>Simulate Traffic Burst</h2>
        <p style="color: var(--text-muted); font-size: 13px; margin-bottom: 16px;">
          Demonstrates how Priority PayGo eliminates 429 RESOURCE_EXCEEDED throttling under high cluster contention.
        </p>
        <div class="form-group">
          <label>Concurrent Requests</label>
          <input type="number" id="sim-count" value="50" min="10" max="100">
        </div>
        <div class="form-group">
          <label>Cluster Contention Level</label>
          <select id="sim-contention">
            <option value="low">Low Contention (10% standard drop risk)</option>
            <option value="medium" selected>Medium Contention (30% standard drop risk)</option>
            <option value="high">Severe Contention (55% standard drop risk)</option>
          </select>
        </div>
        <button class="btn" onclick="runSimulation()">Launch Burst Simulation</button>
      </div>

      <div class="card">
        <h2>Simulation Results</h2>
        <div class="telemetry-row">
          <span>Standard PayGo Success Rate</span>
          <span id="sim-std-rate" style="color: var(--warning)">-</span>
        </div>
        <div class="telemetry-row">
          <span>Priority PayGo Success Rate</span>
          <span id="sim-prio-rate" style="color: var(--success)">-</span>
        </div>
        <div class="telemetry-row">
          <span>Standard Throttled (429 Drops)</span>
          <span id="sim-std-drops" style="color: var(--danger)">-</span>
        </div>
        <div class="telemetry-row">
          <span>Priority Throttled (429 Drops)</span>
          <span id="sim-prio-drops" style="color: var(--success)">-</span>
        </div>
        <label style="margin-top: 16px;">Architectural Takeaway</label>
        <pre id="sim-insight">Launch simulation to view comparison...</pre>
      </div>
    </div>
  </div>

  <!-- TAB 3: FINOPS CALCULATOR -->
  <div id="tab-finops" class="tab-content">
    <div class="grid-2">
      <div class="card">
        <h2>Monthly Workload Parameters</h2>
        <div class="form-group">
          <label>Model</label>
          <select id="fin-model" onchange="calculateFinOps()">
            <option value="gemini-2.5-pro">Gemini 2.5 Pro</option>
            <option value="gemini-2.5-flash" selected>Gemini 2.5 Flash</option>
            <option value="gemini-2.5-flash-lite">Gemini 2.5 Flash-Lite</option>
          </select>
        </div>
        <div class="form-group">
          <label>Monthly Token Volume (Millions): <span id="fin-vol-val">50M</span></label>
          <input type="range" id="fin-volume" min="5" max="300" step="5" value="50" oninput="updateFinOpsSliders()">
        </div>
        <div class="form-group">
          <label>% Workload Routed to Flex / Batch (50% Off): <span id="fin-flex-val">30%</span></label>
          <input type="range" id="fin-flex" min="0" max="80" step="5" value="30" oninput="updateFinOpsSliders()">
        </div>
        <div class="form-group">
          <label>% Workload Routed to Priority PayGo (1.8x Rate): <span id="fin-prio-val">15%</span></label>
          <input type="range" id="fin-prio" min="0" max="40" step="5" value="15" oninput="updateFinOpsSliders()">
        </div>
      </div>

      <div class="card">
        <h2>FinOps Analysis & ROI</h2>
        <div class="telemetry-row">
          <span>Baseline Standard PayGo Spend</span>
          <span id="fin-baseline" style="color: var(--danger)">-</span>
        </div>
        <div class="telemetry-row">
          <span>Optimized Multi-Tier Spend</span>
          <span id="fin-optimized" style="color: var(--success)">-</span>
        </div>
        <div class="telemetry-row">
          <span>Net Monthly Dollar Savings</span>
          <span id="fin-savings" style="color: var(--primary); font-size: 16px;">-</span>
        </div>
        <div class="telemetry-row">
          <span>1 GSU Commitment Fixed Cost (1-Year)</span>
          <span id="fin-pt-cost">-</span>
        </div>
        <div class="telemetry-row">
          <span>Provisioned Throughput Break-Even</span>
          <span id="fin-pt-breakeven" style="color: var(--warning)">-</span>
        </div>
        <label style="margin-top: 14px;">Executive Recommendation</label>
        <pre id="fin-recommendation">-</pre>
      </div>
    </div>
  </div>

  <div id="toast-container"></div>

  <script>
    function showToast(msg, type = 'info') {
      const container = document.getElementById('toast-container');
      const toast = document.createElement('div');
      toast.className = `toast ${type}`;
      toast.innerText = msg;
      container.appendChild(toast);
      setTimeout(() => toast.remove(), 4000);
    }

    function switchTab(tabId) {
      document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
      document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
      event.target.classList.add('active');
      document.getElementById('tab-' + tabId).classList.add('active');
      if (tabId === 'finops') calculateFinOps();
    }

    function setPrompt(text, tier) {
      document.getElementById('req-prompt').value = text;
      document.getElementById('req-tier').value = tier;
    }

    async function sendGenerate() {
      const tier = document.getElementById('req-tier').value;
      const model = document.getElementById('req-model').value;
      const prompt = document.getElementById('req-prompt').value;

      document.getElementById('tel-status').innerText = 'Processing...';
      try {
        const res = await fetch('/api/generate', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ prompt, tier, model })
        });
        const data = await res.json();
        
        document.getElementById('tel-status').innerText = 'Completed';
        document.getElementById('tel-traffic-type').innerText = data.traffic_type;
        document.getElementById('tel-latency').innerText = data.latency_ms + ' ms';
        document.getElementById('tel-tokens').innerText = `${data.total_tokens} (${data.prompt_tokens} in / ${data.candidate_tokens} out)`;
        document.getElementById('tel-cost').innerText = '$' + data.estimated_cost_usd.toFixed(6);
        document.getElementById('tel-headers').innerText = JSON.stringify(data.headers_sent, null, 2);
        document.getElementById('tel-output').innerText = data.text;
        showToast(`Request completed via ${tier}`, 'success');
      } catch (err) {
        showToast('Request failed: ' + err.message, 'warning');
      }
    }

    async function runSimulation() {
      const count = parseInt(document.getElementById('sim-count').value, 10);
      const contention = document.getElementById('sim-contention').value;

      try {
        const res = await fetch('/api/simulate-traffic', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ requests_count: count, contention_level: contention })
        });
        const data = await res.json();
        
        document.getElementById('sim-std-rate').innerText = data.standard_paygo.success_rate_pct + '%';
        document.getElementById('sim-prio-rate').innerText = data.priority_paygo.success_rate_pct + '%';
        document.getElementById('sim-std-drops').innerText = data.standard_paygo.throttled_429 + ' dropped (429)';
        document.getElementById('sim-prio-drops').innerText = data.priority_paygo.throttled_429 + ' dropped';
        document.getElementById('sim-insight').innerText = data.insight;
        showToast('Traffic burst simulation completed', 'success');
      } catch (err) {
        showToast('Simulation failed: ' + err.message, 'warning');
      }
    }

    function updateFinOpsSliders() {
      document.getElementById('fin-vol-val').innerText = document.getElementById('fin-volume').value + 'M';
      document.getElementById('fin-flex-val').innerText = document.getElementById('fin-flex').value + '%';
      document.getElementById('fin-prio-val').innerText = document.getElementById('fin-prio').value + '%';
      calculateFinOps();
    }

    async function calculateFinOps() {
      const model = document.getElementById('fin-model').value;
      const volume = parseFloat(document.getElementById('fin-volume').value);
      const flex = parseFloat(document.getElementById('fin-flex').value) / 100.0;
      const prio = parseFloat(document.getElementById('fin-prio').value) / 100.0;

      try {
        const res = await fetch('/api/calculate-finops', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ model, monthly_tokens_millions: volume, offline_ratio: flex, priority_ratio: prio })
        });
        const data = await res.json();
        const p = data.monthly_projection;
        const pt = data.pt_break_even;

        document.getElementById('fin-baseline').innerText = '$' + p.baseline_monthly_spend_usd.toLocaleString();
        document.getElementById('fin-optimized').innerText = '$' + p.optimized_monthly_spend_usd.toLocaleString();
        document.getElementById('fin-savings').innerText = `$${p.monthly_savings_usd.toLocaleString()} (${p.savings_percentage}% Saved)`;
        document.getElementById('fin-pt-cost').innerText = '$' + pt.monthly_fixed_commitment_usd.toLocaleString() + ' / month';
        document.getElementById('fin-pt-breakeven').innerText = pt.break_even_monthly_tokens_millions.toLocaleString() + 'M tokens/mo';
        document.getElementById('fin-recommendation').innerText = pt.recommendation;
      } catch (err) {
        console.error(err);
      }
    }

    // Auto calculate on load
    window.addEventListener('DOMContentLoaded', calculateFinOps);
  </script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index():
    """Serves the single-page visual studio."""
    return HTML_PAGE


def main():
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8082"))
    print(f"\n🚀 Vertex AI Consumption Options Web Studio running at: http://{host}:{port}\n")
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
