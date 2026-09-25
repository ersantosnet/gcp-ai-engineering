"""Interactive Context Caching Dashboard (`web_ui.py` on `127.0.0.1:8082`).

Compares Implicit Caching (90% discount, enabled by default) vs. Explicit Caching
(60-minute default TTL, ADK ContextCacheConfig & Cross-Session API Caches) with
live token breakdown bars and zero native browser alerts.
"""

from __future__ import annotations

import os
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel
import uvicorn

from caching import (
    run_adk_app_context_cache_demo,
    run_cross_session_explicit_cache_demo,
    run_implicit_cache_demo,
)
from data.synthetic_knowledge_base import (
    BENCHMARK_QUERIES,
    BenchmarkQuery,
    build_full_static_prefix,
    estimate_token_count,
)

load_dotenv()

app = FastAPI(title="Google ADK Context Caching Demo")


class RunBenchmarkRequest(BaseModel):
    custom_question: str | None = None
    ttl_seconds: int = 3600


@app.get("/api/corpus-info")
async def get_corpus_info() -> dict[str, Any]:
    prefix = build_full_static_prefix()
    return {
        "char_count": len(prefix),
        "estimated_tokens": estimate_token_count(prefix),
        "gemini_2_5_floor": 2048,
        "default_ttl_seconds": 3600,
        "discount_pct": 90,
        "queries": BENCHMARK_QUERIES,
    }


@app.post("/api/run-comparison")
async def run_comparison(req: RunBenchmarkRequest) -> JSONResponse:
    queries: list[BenchmarkQuery] = list(BENCHMARK_QUERIES[:2])
    if req.custom_question and req.custom_question.strip():
        queries[0] = {
            "id": "CUSTOM",
            "title": "Custom User Query",
            "question": req.custom_question.strip(),
            "expected_keyword": "",
            "target_section": "Project Atlas Runbook v4.2",
        }

    implicit_rows = await run_implicit_cache_demo(queries=queries)
    adk_explicit_rows = await run_adk_app_context_cache_demo(
        queries=queries,
        ttl_seconds=req.ttl_seconds,
    )
    cross_session_log = await run_cross_session_explicit_cache_demo(
        queries=queries,
        initial_ttl_seconds=req.ttl_seconds,
        updated_ttl_seconds=req.ttl_seconds * 2,
    )

    return JSONResponse(
        {
            "status": "ok",
            "implicit": [r.to_dict() for r in implicit_rows],
            "adk_explicit": [r.to_dict() for r in adk_explicit_rows],
            "cross_session": {
                **cross_session_log,
                "turns": [t.to_dict() for t in cross_session_log["turns"]],
            },
        }
    )


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>Google ADK Context Caching Studio — Implicit vs. Explicit Caching</title>
  <style>
    :root {
      --bg: #0b1020;
      --card: #141c33;
      --border: #263354;
      --text: #e2e8f0;
      --muted: #94a3b8;
      --blue: #38bdf8;
      --green: #34d399;
      --amber: #fbbf24;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      padding: 24px;
    }
    .container { max-width: 1240px; margin: 0 auto; }
    .header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 20px;
      border-bottom: 1px solid var(--border);
      padding-bottom: 16px;
    }
    .badge {
      display: inline-block;
      padding: 4px 10px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 600;
      background: rgba(56, 189, 248, 0.15);
      color: var(--blue);
      border: 1px solid rgba(56, 189, 248, 0.35);
    }
    .hero-cards {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 16px;
      margin-bottom: 20px;
    }
    .card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px;
    }
    .stat-big { font-size: 32px; font-weight: 800; margin: 6px 0; }
    .blue { color: var(--blue); }
    .green { color: var(--green); }
    .controls {
      display: flex;
      gap: 12px;
      margin-bottom: 20px;
      align-items: center;
    }
    input[type="text"] {
      flex: 1;
      background: #0f1629;
      border: 1px solid var(--border);
      color: var(--text);
      padding: 12px 14px;
      border-radius: 8px;
      font-size: 14px;
    }
    button {
      background: linear-gradient(135deg, #0284c7, #059669);
      color: white;
      border: none;
      padding: 12px 20px;
      border-radius: 8px;
      font-weight: 600;
      cursor: pointer;
    }
    button:disabled { opacity: 0.55; cursor: not-allowed; }
    table {
      width: 100%;
      border-collapse: collapse;
      margin-top: 12px;
      font-size: 13px;
    }
    th, td {
      border-bottom: 1px solid var(--border);
      padding: 10px 8px;
      text-align: left;
    }
    th { color: var(--muted); font-weight: 600; }
    #toast {
      position: fixed;
      top: 20px;
      right: 20px;
      background: #1e293b;
      border-left: 4px solid var(--green);
      color: var(--text);
      padding: 12px 16px;
      border-radius: 8px;
      display: none;
      box-shadow: 0 10px 25px rgba(0,0,0,0.45);
      z-index: 999;
    }
  </style>
</head>
<body>
  <div id="toast" role="status"></div>
  <div class="container">
    <div class="header">
      <div>
        <h1 style="margin:0 0 6px 0; font-size:24px;">⚡ Google ADK Context Caching Studio</h1>
        <div style="color:var(--muted); font-size:14px;">
          Avoid re-processing repeated tokens (system instructions, reference docs, long conversations) on every API call.
        </div>
      </div>
      <span class="badge">Synthetic Corpus: ~7,450 Tokens (&gt;2,048 Gemini 2.5 Floor)</span>
    </div>

    <div class="hero-cards">
      <div class="card">
        <div style="color:var(--blue); font-weight:700; font-size:16px;">Implicit Caching (Enabled by Default)</div>
        <div class="stat-big blue">90% Discount</div>
        <div style="color:var(--muted); font-size:13px;">
          Place large, common content at the start of prompts. Send requests with similar prefixes close together. No setup required — savings are automatic.
        </div>
      </div>
      <div class="card">
        <div style="color:var(--green); font-weight:700; font-size:16px;">Explicit Caching (API-Managed Caches)</div>
        <div class="stat-big green">TTL 60 min default</div>
        <div style="color:var(--muted); font-size:13px;">
          Manually declare cached content via ADK <code>ContextCacheConfig</code> or Gemini API (<code>create</code>, <code>update</code>, <code>delete</code>). 90% discount on Gemini 2.5+. Ideal for long docs reused across sessions.
        </div>
      </div>
    </div>

    <div class="card">
      <div class="controls">
        <input id="queryInput" type="text" value="What are the exact RTO and RPO targets for Tier-0 Mission-Critical Workloads in Project Atlas, and what is the explicit cache break-even threshold?" />
        <button id="runBtn" onclick="runBenchmark()">Run Live ADK Cache Benchmark</button>
      </div>
      <div id="statusBanner" role="status" style="color:var(--muted); font-size:13px;">
        Click <strong>Run Live ADK Cache Benchmark</strong> to compare Implicit Caching, ADK <code>ContextCacheConfig</code>, and Cross-Session Explicit Caching on Vertex AI.
      </div>
      <div id="resultsArea"></div>
    </div>
  </div>

  <script>
    function showToast(msg) {
      const el = document.getElementById("toast");
      el.textContent = msg;
      el.style.display = "block";
      setTimeout(() => { el.style.display = "none"; }, 4000);
    }

    function renderTable(title, rows) {
      let html = `<h3 style="margin-top:22px; margin-bottom:6px;">${title}</h3>`;
      html += `<table><thead><tr>
        <th>Turn / Session</th>
        <th>Total Prompt Tokens</th>
        <th>Cached Tokens (90% Off)</th>
        <th>Cache Hit %</th>
        <th>Std Cost / 1k</th>
        <th>Cached Cost / 1k</th>
        <th>Savings %</th>
        <th>Cache ID & TTL</th>
      </tr></thead><tbody>`;
      for (const r of rows) {
        const shortCache = r.cache_name ? r.cache_name.split('/').pop() : 'N/A';
        html += `<tr>
          <td>Turn ${r.turn_number} (<code>${r.query_id}</code>)</td>
          <td>${r.prompt_tokens.toLocaleString()}</td>
          <td style="color:#34d399; font-weight:700;">${r.cached_tokens.toLocaleString()}</td>
          <td>${r.cache_hit_ratio_pct}%</td>
          <td>$${r.standard_input_cost_usd_per_1k_calls.toFixed(4)}</td>
          <td style="color:#38bdf8; font-weight:700;">$${r.actual_input_cost_usd_per_1k_calls.toFixed(4)}</td>
          <td style="color:#fbbf24; font-weight:700;">${r.cost_savings_pct}%</td>
          <td><code>${shortCache}</code> (${r.cache_ttl_seconds}s)</td>
        </tr>`;
      }
      html += `</tbody></table>`;
      return html;
    }

    async function runBenchmark() {
      const btn = document.getElementById("runBtn");
      const status = document.getElementById("statusBanner");
      const area = document.getElementById("resultsArea");
      const q = document.getElementById("queryInput").value;

      btn.disabled = true;
      status.textContent = "⏳ Running Implicit Caching, ADK App ContextCacheConfig, and Cross-Session Explicit Cache lifecycle on Gemini 2.5 Flash...";

      try {
        const res = await fetch("/api/run-comparison", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ custom_question: q, ttl_seconds: 3600 })
        });
        const data = await res.json();
        area.innerHTML =
          renderTable("1. Implicit Caching (Prefix @ Start of Prompt, Default Enabled)", data.implicit) +
          renderTable("2A. Explicit Caching — ADK App ContextCacheConfig (Turn 1 Fingerprints -> Turn 2 Caches)", data.adk_explicit) +
          renderTable("2B. Explicit Caching — Cross-Session Gemini API Cache (Immediate Turn 1 Hit Across Independent Sessions)", data.cross_session.turns);
        status.innerHTML = `✅ Completed! Explicit Cache <code>${data.cross_session.cache_name.split('/').pop()}</code> created (TTL=${data.cross_session.initial_ttl_seconds}s), updated to ${data.cross_session.updated_ttl_seconds}s, and cleanly deleted.`;
        showToast("Live ADK Context Caching benchmark completed!");
      } catch (err) {
        status.textContent = "Error executing benchmark: " + String(err);
      } finally {
        btn.disabled = false;
      }
    }
  </script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
async def index() -> str:
    return HTML_PAGE


if __name__ == "__main__":
    host = os.getenv("WEB_UI_HOST", "127.0.0.1")
    port = int(os.getenv("WEB_UI_PORT", "8082"))
    print(f"🚀 Google ADK Context Caching Studio running at: http://localhost:{port}")
    uvicorn.run(app, host=host, port=port)
