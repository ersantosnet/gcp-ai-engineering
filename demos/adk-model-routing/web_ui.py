"""Interactive Side-by-Side Model Routing Comparison Web UI (`web_ui.py` on `127.0.0.1:8081`).

Visualizes the Google ADK Model Routing architecture and compares all 3 routing patterns
side-by-side on any incoming query:
  1. **Rule-Based Router (`< 1ms`)**       — Regex, keyword, and prompt length heuristics
  2. **LLM-Based Router (`500ms+`)**       — Dedicated router LLM classifier call
  3. **Semantic Vector Router (`~5ms`)**   — Live `gemini-embedding-001` (`3072`-d) vector cosine similarity

Cloudtop & Security Standards:
  - Binds strictly to `127.0.0.1:8081` and prints `http://localhost:8081` for VS Code Remote SSH port forwarding.
  - Zero native browser blocking alerts (`window.alert`, `window.confirm`, `window.prompt`); uses
    accessible toast notifications (`role="status"`) and safe DOM `textContent` rendering.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
import os
from typing import Any
import warnings

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from pydantic import Field
import uvicorn

warnings.filterwarnings("ignore", message=r".*automatic function calling.*")

from adk_router_agent.agent import LLM_ROUTER
from adk_router_agent.agent import RULE_ROUTER
from adk_router_agent.agent import SEMANTIC_ROUTER
from adk_router_agent.agent import execute_routed_adk_query
from data.synthetic_queries import EVAL_BENCHMARK_QUERIES
from data.synthetic_queries import EXEMPLAR_UTTERANCES
from data.synthetic_queries import FEATURED_THREE_PATTERN_EXAMPLES
from data.synthetic_queries import MODEL_TIER_SPECS
from demo import run_benchmark_suite

WEB_HOST = os.getenv("WEB_UI_HOST", "127.0.0.1")
WEB_PORT = int(os.getenv("WEB_UI_PORT", "8081"))


@asynccontextmanager
async def lifespan(app: FastAPI):
  """Pre-warms the `24 x 3072` `gemini-embedding-001` exemplar vector index on startup."""
  SEMANTIC_ROUTER.ensure_index()
  yield


app = FastAPI(
    title="Google ADK Model Routing — Rule-Based vs. LLM-Based vs. Semantic Inspector",
    version="0.1.0",
    lifespan=lifespan,
)


class CompareRequest(BaseModel):
  query: str = Field(min_length=2, max_length=2000)
  active_pattern_for_adk: str = Field(
      default="semantic",
      pattern="^(rule_based|llm_based|semantic)$",
  )
  execute_adk_generation: bool = Field(default=True)


@app.get("/api/health")
async def api_health() -> dict[str, Any]:
  mat = SEMANTIC_ROUTER.ensure_index()
  return {
      "status": "ok",
      "embedding_model": "gemini-embedding-001",
      "exemplar_matrix_shape": list(mat.shape),
      "tiers": MODEL_TIER_SPECS,
  }


@app.get("/api/presets")
async def api_presets() -> dict[str, Any]:
  return {
      "tiers": MODEL_TIER_SPECS,
      "featured_examples": FEATURED_THREE_PATTERN_EXAMPLES,
      "benchmark_queries": EVAL_BENCHMARK_QUERIES,
      "exemplar_count": len(EXEMPLAR_UTTERANCES),
  }


@app.post("/api/compare-routers")
async def api_compare_routers(req: CompareRequest) -> dict[str, Any]:
  """Evaluates `req.query` across all 3 routers side-by-side and runs the ADK agent for `active_pattern_for_adk`."""
  d_rule = RULE_ROUTER.route(req.query)
  d_llm = LLM_ROUTER.route(req.query)
  d_sem = SEMANTIC_ROUTER.route(req.query)

  adk_execution = await execute_routed_adk_query(
      req.query,
      pattern=req.active_pattern_for_adk,
      execute_generation=req.execute_adk_generation,
  )
  return {
      "query": req.query,
      "decisions": {
          "rule_based": d_rule.model_dump(),
          "llm_based": d_llm.model_dump(),
          "semantic": d_sem.model_dump(),
      },
      "adk_execution": adk_execution,
  }


@app.get("/api/benchmark")
async def api_benchmark() -> dict[str, Any]:
  return await run_benchmark_suite()


INDEX_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Google ADK Model Routing — Rule-Based vs. LLM-Based vs. Semantic</title>
  <style>
    :root {
      --bg: #0b1020;
      --panel: #131c33;
      --panel-alt: #192442;
      --border: #2a3a68;
      --text: #f1f5f9;
      --muted: #94a3b8;
      --pro: #3b82f6;
      --flash: #f59e0b;
      --lite: #10b981;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }
    header {
      padding: 18px 28px;
      background: linear-gradient(90deg, #0f172a 0%, #1e1b4b 100%);
      border-bottom: 1px solid var(--border);
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 12px;
    }
    header h1 { margin: 0; font-size: 1.25rem; }
    header p { margin: 4px 0 0; font-size: 0.84rem; color: var(--muted); }
    .tier-pills { display: flex; gap: 8px; flex-wrap: wrap; }
    .pill {
      padding: 5px 12px;
      border-radius: 999px;
      font-size: 0.76rem;
      font-weight: 600;
      border: 1px solid var(--border);
      background: var(--panel-alt);
    }
    .pill.pro { border-color: var(--pro); color: #60a5fa; }
    .pill.flash { border-color: var(--flash); color: #fbbf24; }
    .pill.lite { border-color: var(--lite); color: #34d399; }
    main {
      max-width: 1420px;
      margin: 0 auto;
      padding: 20px 28px;
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 18px;
    }
    .full-width { grid-column: 1 / -1; }
    .card {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px;
    }
    .card.recommended {
      border: 2px solid var(--lite);
      box-shadow: 0 0 24px rgba(16, 185, 129, 0.12);
    }
    .card h2 {
      margin: 0 0 10px;
      font-size: 1rem;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    .preset-row {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      margin-bottom: 12px;
    }
    .preset-btn {
      background: var(--panel-alt);
      color: var(--text);
      border: 1px solid var(--border);
      padding: 7px 12px;
      border-radius: 8px;
      font-size: 0.78rem;
      cursor: pointer;
    }
    .preset-btn:hover { border-color: #60a5fa; }
    textarea {
      width: 100%;
      min-height: 70px;
      padding: 12px;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: #080d1a;
      color: var(--text);
      font-family: inherit;
      font-size: 0.9rem;
      margin-bottom: 12px;
    }
    button.primary {
      background: linear-gradient(135deg, #10b981, #3b82f6);
      color: #fff;
      border: none;
      padding: 10px 20px;
      border-radius: 8px;
      font-weight: 600;
      cursor: pointer;
    }
    .model-badge {
      display: inline-block;
      padding: 6px 12px;
      border-radius: 8px;
      font-weight: 700;
      font-size: 0.85rem;
      margin: 6px 0;
    }
    .model-pro { background: rgba(59,130,246,0.18); border: 1px solid var(--pro); color: #93c5fd; }
    .model-flash { background: rgba(245,158,11,0.18); border: 1px solid var(--flash); color: #fde68a; }
    .model-lite { background: rgba(16,185,129,0.18); border: 1px solid var(--lite); color: #6ee7b7; }
    .meta-line { font-size: 0.8rem; color: var(--muted); margin: 4px 0; }
    pre {
      background: #070b15;
      border: 1px solid #1e293b;
      border-radius: 8px;
      padding: 12px;
      overflow-x: auto;
      font-size: 0.82rem;
      white-space: pre-wrap;
      word-break: break-word;
    }
    #toast-container {
      position: fixed;
      bottom: 20px;
      right: 20px;
      z-index: 9999;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .toast {
      background: #1e293b;
      border-left: 4px solid var(--lite);
      color: var(--text);
      padding: 10px 16px;
      border-radius: 8px;
      font-size: 0.84rem;
    }
  </style>
</head>
<body>
  <header>
    <div>
      <h1>🧭 Google ADK Model Routing — Rule-Based vs. LLM-Based vs. Semantic (`gemini-embedding-001`)</h1>
      <p>Route each query to the smallest Gemini model that can handle it to balance quality, cost, and latency</p>
    </div>
    <div class="tier-pills">
      <span class="pill pro">Gemini 2.5 Pro • Complex Reasoning & Code</span>
      <span class="pill flash">Gemini 2.5 Flash • Writing & Summarisation</span>
      <span class="pill lite">Gemini 2.5 Flash-Lite • Classification & Extraction</span>
      <span class="pill" id="status-banner" role="status">Ready (24x3072 Index Active)</span>
    </div>
  </header>

  <main>
    <section class="card full-width">
      <h2>1️⃣ Test Query Across All 3 Routing Patterns Side-by-Side</h2>
      <div class="preset-row">
        <button type="button" class="preset-btn" onclick="setPreset('Classify the sentiment of this review as POSITIVE or NEGATIVE and extract the order ID: Order #ORD-9921 arrived early!')">🟢 Example 1: Flash-Lite (Classification/Extraction)</button>
        <button type="button" class="preset-btn" onclick="setPreset('Condense the transcript from yesterday\\'s Q3 product roadmap sync into a friendly three-bullet update email for leadership.')">🟡 Example 2: Flash (Summarisation & Writing)</button>
        <button type="button" class="preset-btn" onclick="setPreset('Design a multi-region active-active Spanner and GKE architecture with formal RPO/RTO failure proofs and Python retry middleware.')">🔵 Example 3: Pro (Complex Architecture & Code)</button>
        <button type="button" class="preset-btn" onclick="setPreset('Label this single sentence as Positive or Negative: I love how clean the new Python SDK code generation docs are!')">⚠️ Nuanced Trap #1 (Tricks Rule-Based Keyword)</button>
        <button type="button" class="preset-btn" onclick="setPreset('Derive the Nash equilibrium for a 3-player Vickrey auction when bidders have correlated private priors.')">⚠️ Nuanced Trap #2 (Tricks Rule-Based Length)</button>
      </div>
      <textarea id="query-input">Label this single sentence as Positive or Negative: I love how clean the new Python SDK code generation docs are!</textarea>
      <div style="display:flex; gap:12px; align-items:center;">
        <button type="button" class="primary" onclick="compareRouters()">🚀 Route Query Across All 3 Patterns & Run ADK Agent</button>
      </div>
    </section>

    <!-- Pattern 1: Rule-Based -->
    <section class="card">
      <h2>
        <span>Pattern 1: Rule-Based</span>
        <span class="pill">Speed: &lt; 1ms | Quality: Low</span>
      </h2>
      <div id="rule-badge" class="model-badge model-lite">Waiting...</div>
      <div class="meta-line" id="rule-meta">Latency: — | Savings vs Pro: —</div>
      <pre id="rule-rationale">Click "Route Query" to evaluate...</pre>
    </section>

    <!-- Pattern 2: LLM-Based -->
    <section class="card">
      <h2>
        <span>Pattern 2: LLM-Based</span>
        <span class="pill">Speed: 500ms+ | Quality: High</span>
      </h2>
      <div id="llm-badge" class="model-badge model-flash">Waiting...</div>
      <div class="meta-line" id="llm-meta">Latency: — | Savings vs Pro: —</div>
      <pre id="llm-rationale">Click "Route Query" to evaluate...</pre>
    </section>

    <!-- Pattern 3: Semantic Vector Router -->
    <section class="card recommended">
      <h2>
        <span>Pattern 3: Semantic (Recommended)</span>
        <span class="pill lite">Speed: ~5ms | Quality: High</span>
      </h2>
      <div id="sem-badge" class="model-badge model-lite">Waiting...</div>
      <div class="meta-line" id="sem-meta">Vector Lookup: — | Savings vs Pro: —</div>
      <pre id="sem-rationale">Click "Route Query" to evaluate...</pre>
    </section>

    <!-- Live ADK Response -->
    <section class="card full-width">
      <h2>🤖 Live Google ADK Execution Result (Dispatched by Semantic Vector Router)</h2>
      <pre id="adk-response-box">Waiting for execution...</pre>
    </section>
  </main>

  <div id="toast-container" aria-live="polite"></div>

  <script>
    function showToast(msg) {
      const container = document.getElementById('toast-container');
      const el = document.createElement('div');
      el.className = 'toast';
      el.setAttribute('role', 'status');
      el.textContent = msg;
      container.appendChild(el);
      setTimeout(() => el.remove(), 3200);
    }

    function setPreset(text) {
      document.getElementById('query-input').value = text;
      compareRouters();
    }

    function badgeClassForModel(modelId) {
      if (modelId.includes('flash-lite')) return 'model-badge model-lite';
      if (modelId.includes('pro')) return 'model-badge model-pro';
      return 'model-badge model-flash';
    }

    function renderPatternCard(prefix, dec) {
      const badge = document.getElementById(prefix + '-badge');
      badge.className = badgeClassForModel(dec.selected_model);
      badge.textContent = dec.display_name + ' (' + dec.selected_model + ')';

      const meta = document.getElementById(prefix + '-meta');
      meta.textContent = 'Latency: ' + dec.routing_latency_ms + ' ms | Confidence: ' + dec.confidence + ' | Cost Savings vs Pro: ' + dec.cost_savings_vs_pro_pct + '%';

      const rationale = document.getElementById(prefix + '-rationale');
      let detail = dec.rationale;
      if (dec.matched_exemplar) {
        detail += '\\n\\nMatched Anchor Utterance:\\n"' + dec.matched_exemplar + '"';
      }
      if (dec.similarity_by_tier) {
        detail += '\\n\\nTier Scores: ' + JSON.stringify(dec.similarity_by_tier);
      }
      rationale.textContent = detail;
    }

    async function compareRouters() {
      const status = document.getElementById('status-banner');
      status.textContent = 'Evaluating 3 Routers + ADK Runner...';
      const query = document.getElementById('query-input').value;
      try {
        const res = await fetch('/api/compare-routers', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({query, active_pattern_for_adk: 'semantic', execute_adk_generation: true})
        });
        const data = await res.json();
        renderPatternCard('rule', data.decisions.rule_based);
        renderPatternCard('llm', data.decisions.llm_based);
        renderPatternCard('sem', data.decisions.semantic);

        const adk = data.adk_execution;
        document.getElementById('adk-response-box').textContent =
          'ADK Specialist Agent: ' + adk.adk_agent_name + ' (' + adk.routed_model_id + ')\\n' +
          'Generation Latency:   ' + adk.generation_latency_ms + ' ms\\n\\n' +
          (adk.agent_response || '');
        status.textContent = 'Routed to ' + adk.routed_model_id;
        showToast('Evaluated all 3 routing patterns!');
      } catch (err) {
        status.textContent = 'Error';
        showToast('Error: ' + err);
      }
    }

    window.addEventListener('DOMContentLoaded', () => {
      compareRouters();
    });
  </script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
async def serve_index() -> HTMLResponse:
  return HTMLResponse(content=INDEX_HTML)


if __name__ == "__main__":
  print("=" * 78)
  print("🧭 Starting Interactive Google ADK Model Routing Inspector Web UI")
  print(f"🔗 Open in Browser (VS Code Port Forwarded): http://localhost:{WEB_PORT}")
  print("=" * 78)
  uvicorn.run(app, host=WEB_HOST, port=WEB_PORT, log_level="info")
