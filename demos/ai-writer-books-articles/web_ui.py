"""Interactive Authoring Studio Web UI (`http://127.0.0.1:8082`).

Provides a dark-mode split-pane Authoring Studio for `demos/ai-writer-books-articles`:
  - Preset selector (4 curated Mini-Books & Technical Articles) + Custom Topic input
  - Live 4-Stage Pipeline Progression (`Blueprint -> Draft v1 -> LoopAgent Critique/Revise -> Published`)
  - Interactive 4-Dimension Editorial Rubric Scorecards (`v1 -> v2`) with `8.8` Quality Gate indicator
  - Draft Version Switcher (`Blueprint`, `Draft v1`, `Final Published Manuscript`)
  - 1-Click Markdown Copy & Download with non-blocking Toast Notifications (zero native browser alerts)
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field
import uvicorn

from ai_writer_agent.agent import root_agent, run_authoring_pipeline
from ai_writer_agent.presets import AuthoringMode, list_presets
from ai_writer_agent.tools import OUTPUT_DIR

app = FastAPI(
    title="Google ADK — AI Writer Authoring Studio",
    description="4-Stage Multi-Agent Book & Technical Article Authoring Studio (SequentialAgent + LoopAgent + exit_loop)",
    version="0.1.0",
)


class GenerateRequest(BaseModel):
    topic: str = Field(..., min_length=3, description="Book or Technical Article topic.")
    authoring_mode: AuthoringMode = Field(default="technical_article")
    preset_id: str | None = Field(default=None)
    quality_threshold: float = Field(default=8.8, ge=5.0, le=9.9)
    max_iterations: int = Field(default=3, ge=1, le=5)


@app.get("/api/presets")
async def api_list_presets() -> dict[str, Any]:
    """Return the 4 curated book and article presets."""
    return {
        "presets": list_presets(),
        "pipeline_topology": {
            "root_agent": root_agent.name,
            "stages": [a.name for a in root_agent.sub_agents],
        },
    }


@app.post("/api/generate")
async def api_generate_manuscript(req: GenerateRequest) -> dict[str, Any]:
    """Execute the 4-Stage ADK Authoring Studio pipeline and return telemetry + drafts."""
    result = await run_authoring_pipeline(
        topic=req.topic,
        authoring_mode=req.authoring_mode,
        preset_id=req.preset_id,
        quality_threshold=req.quality_threshold,
        max_iterations=req.max_iterations,
    )
    return result


@app.get("/api/outputs")
async def api_list_outputs() -> dict[str, Any]:
    """List all exported .md and _audit.json artifacts in output/."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    files = []
    for p in sorted(OUTPUT_DIR.glob("*.md")):
        files.append(
            {
                "filename": p.name,
                "size_bytes": p.stat().st_size,
                "download_url": f"/api/outputs/{p.name}",
            }
        )
    return {"outputs": files}


@app.get("/api/outputs/{filename}")
async def api_download_output(filename: str) -> FileResponse:
    """Download a specific exported .md or .json file from output/ safely."""
    safe_name = Path(filename).name
    target = (OUTPUT_DIR / safe_name).resolve()
    try:
        target.relative_to(OUTPUT_DIR.resolve())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid filename path.") from exc

    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="Manuscript file not found.")

    media_type = "text/markdown; charset=utf-8" if safe_name.endswith(".md") else "application/json"
    return FileResponse(path=target, media_type=media_type, filename=safe_name)


STUDIO_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Google ADK — AI Writer Book & Article Studio</title>
  <style>
    :root {
      --bg: #0b0f19;
      --panel: #111827;
      --panel-alt: #1f2937;
      --border: #334155;
      --text: #f8fafc;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --accent-2: #818cf8;
      --emerald: #10b981;
      --amber: #f59e0b;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }
    header {
      padding: 16px 28px;
      background: linear-gradient(90deg, #0f172a 0%, #1e1b4b 100%);
      border-bottom: 1px solid var(--border);
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    .brand h1 { margin: 0; font-size: 1.25rem; font-weight: 700; color: #fff; }
    .brand p { margin: 2px 0 0; font-size: 0.82rem; color: var(--muted); }
    .badge-pill {
      background: rgba(56, 189, 248, 0.14);
      border: 1px solid var(--accent);
      color: var(--accent);
      padding: 5px 12px;
      border-radius: 999px;
      font-size: 0.78rem;
      font-weight: 600;
    }
    .layout {
      display: grid;
      grid-template-columns: 410px 1fr;
      gap: 20px;
      padding: 20px 28px;
      max-width: 1680px;
      margin: 0 auto;
    }
    .card {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px;
      margin-bottom: 16px;
    }
    .card h2 {
      margin: 0 0 12px;
      font-size: 0.98rem;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--accent);
    }
    .preset-grid {
      display: grid;
      grid-template-columns: 1fr;
      gap: 8px;
      margin-bottom: 14px;
    }
    .preset-btn {
      text-align: left;
      background: var(--panel-alt);
      border: 1px solid var(--border);
      color: var(--text);
      padding: 10px 12px;
      border-radius: 8px;
      cursor: pointer;
      transition: all 0.15s ease;
    }
    .preset-btn:hover, .preset-btn.active {
      border-color: var(--accent);
      background: rgba(56, 189, 248, 0.1);
    }
    .preset-btn .p-mode {
      font-size: 0.7rem;
      font-weight: 700;
      text-transform: uppercase;
      color: var(--emerald);
      display: inline-block;
      margin-bottom: 2px;
    }
    .preset-btn .p-title { font-weight: 600; font-size: 0.88rem; display: block; }
    label { display: block; font-size: 0.82rem; color: var(--muted); margin-bottom: 5px; }
    input[type="text"], select {
      width: 100%;
      background: #0f172a;
      border: 1px solid var(--border);
      color: var(--text);
      padding: 9px 11px;
      border-radius: 8px;
      margin-bottom: 12px;
      font-size: 0.9rem;
    }
    .run-btn {
      width: 100%;
      background: linear-gradient(90deg, #0284c7, #4f46e5);
      color: #fff;
      border: none;
      padding: 12px;
      font-size: 0.95rem;
      font-weight: 700;
      border-radius: 8px;
      cursor: pointer;
    }
    .run-btn:hover { opacity: 0.95; }
    .stepper {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 10px;
      margin-bottom: 16px;
    }
    .step-box {
      background: var(--panel-alt);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 10px 12px;
      font-size: 0.8rem;
    }
    .step-box.done { border-color: var(--emerald); background: rgba(16, 185, 129, 0.09); }
    .step-box strong { display: block; color: #fff; font-size: 0.85rem; }
    .rubric-grid {
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 12px;
      margin-bottom: 16px;
    }
    .score-card {
      background: #0f172a;
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 12px 14px;
    }
    .score-card.approved { border-color: var(--emerald); }
    .tabs {
      display: flex;
      gap: 8px;
      margin-bottom: 12px;
      border-bottom: 1px solid var(--border);
      padding-bottom: 10px;
    }
    .tab-btn {
      background: var(--panel-alt);
      border: 1px solid var(--border);
      color: var(--text);
      padding: 7px 14px;
      border-radius: 6px;
      cursor: pointer;
      font-size: 0.84rem;
      font-weight: 600;
    }
    .tab-btn.active {
      background: var(--accent);
      color: #0f172a;
      border-color: var(--accent);
    }
    pre.manuscript-view {
      background: #090d16;
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 18px;
      white-space: pre-wrap;
      word-break: break-word;
      max-height: 540px;
      overflow-y: auto;
      font-family: 'JetBrains Mono', monospace;
      font-size: 0.84rem;
      color: #e2e8f0;
    }
    #toast-banner {
      position: fixed;
      bottom: 22px;
      right: 24px;
      background: #065f46;
      border: 1px solid var(--emerald);
      color: #fff;
      padding: 12px 18px;
      border-radius: 8px;
      font-size: 0.88rem;
      display: none;
      z-index: 1000;
      box-shadow: 0 10px 25px rgba(0,0,0,0.45);
    }
  </style>
</head>
<body>
  <header>
    <div class="brand">
      <h1>📚 Google ADK — AI Writer: Book & Technical Article Studio</h1>
      <p>4-Stage Orchestration: BlueprintArchitectAgent → InitialDraftWriterAgent → LoopAgent (Critic + Reviser + exit_loop) → PublisherExporterAgent</p>
    </div>
    <span class="badge-pill">SequentialAgent + LoopAgent (escalate=True)</span>
  </header>

  <div class="layout">
    <div>
      <div class="card">
        <h2>1. Curated GCP & ADK Authoring Presets</h2>
        <div id="preset-list" class="preset-grid"></div>

        <h2>2. Studio Configuration</h2>
        <label for="topic-input">Manuscript Title / Topic</label>
        <input id="topic-input" type="text" value="Designing Production Multi-Agent Systems with Google ADK" />

        <label for="mode-select">Authoring Format Mode</label>
        <select id="mode-select">
          <option value="technical_article">📄 Deep-Dive Technical Article (4-5 Sections)</option>
          <option value="mini_book">📚 Multi-Chapter Mini-Book (3 O'Reilly Chapters)</option>
        </select>

        <button class="run-btn" onclick="runStudioPipeline()">🚀 Run 4-Stage Authoring Pipeline</button>
      </div>

      <div class="card">
        <h2>3. Stage Execution Trace</h2>
        <div id="stage-trace-list" style="font-size:0.82rem; color:var(--muted);">
          Select a preset or click Run to execute the 4-stage pipeline.
        </div>
      </div>
    </div>

    <div>
      <div class="stepper" id="pipeline-stepper">
        <div class="step-box done"><strong>Stage 1: Blueprint</strong>BlueprintArchitectAgent</div>
        <div class="step-box done"><strong>Stage 2: Draft v1</strong>InitialDraftWriterAgent</div>
        <div class="step-box done"><strong>Stage 3: LoopAgent</strong>Critic + Reviser + exit_loop</div>
        <div class="step-box done"><strong>Stage 4: Publisher</strong>export_manuscript_markdown</div>
      </div>

      <div class="card">
        <h2>4-Dimension Editorial Critique Rubric Scorecards (Quality Gate ≥ 8.8 / 10.0)</h2>
        <div id="rubric-container" class="rubric-grid"></div>
      </div>

      <div class="card">
        <div class="tabs">
          <button class="tab-btn active" id="tab-published" onclick="switchView('published')">✨ Final Published Manuscript (v2)</button>
          <button class="tab-btn" id="tab-v1" onclick="switchView('v1')">📝 Initial Draft (v1)</button>
          <button class="tab-btn" id="tab-blueprint" onclick="switchView('blueprint')">📐 Stage 1 Blueprint</button>
          <button class="tab-btn" style="margin-left:auto;" onclick="copyActiveMarkdown()">📋 Copy Markdown</button>
          <a id="download-link" class="tab-btn" style="text-decoration:none; display:inline-block;" href="#" download>💾 Download .md</a>
        </div>
        <pre id="manuscript-viewer" class="manuscript-view">Loading studio...</pre>
      </div>
    </div>
  </div>

  <div id="toast-banner" role="status" aria-live="polite"></div>

  <script>
    let currentResult = null;
    let activePresetId = 'adk-multi-agent-article';
    let currentTab = 'published';

    function showToast(msg) {
      const el = document.getElementById('toast-banner');
      el.textContent = msg;
      el.style.display = 'block';
      setTimeout(() => { el.style.display = 'none'; }, 3200);
    }

    async function loadPresets() {
      const res = await fetch('/api/presets');
      const data = await res.json();
      const container = document.getElementById('preset-list');
      container.innerHTML = '';
      data.presets.forEach(p => {
        const btn = document.createElement('button');
        btn.className = 'preset-btn' + (p.id === activePresetId ? ' active' : '');
        btn.innerHTML = `<span class="p-mode">${p.authoring_mode === 'mini_book' ? '📚 3-Chapter Mini-Book' : '📄 Technical Article'}</span><span class="p-title">${p.title}</span>`;
        btn.onclick = () => {
          activePresetId = p.id;
          document.getElementById('topic-input').value = p.title;
          document.getElementById('mode-select').value = p.authoring_mode;
          document.querySelectorAll('.preset-btn').forEach(b => b.classList.remove('active'));
          btn.classList.add('active');
          runStudioPipeline();
        };
        container.appendChild(btn);
      });
    }

    async function runStudioPipeline() {
      const topic = document.getElementById('topic-input').value;
      const authoring_mode = document.getElementById('mode-select').value;
      showToast('Running 4-Stage SequentialAgent + LoopAgent pipeline...');

      const res = await fetch('/api/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          topic,
          authoring_mode,
          preset_id: activePresetId,
          quality_threshold: 8.8,
          max_iterations: 3
        })
      });
      currentResult = await res.json();
      renderResult(currentResult);
      showToast(`Approved (${currentResult.final_approved_score}/10) & exported via exit_loop!`);
    }

    function renderResult(data) {
      const traceEl = document.getElementById('stage-trace-list');
      traceEl.innerHTML = data.stage_trace.map(s =>
        `<div style="margin-bottom:8px; padding-bottom:8px; border-bottom:1px solid #1e293b;">
          <strong style="color:#38bdf8;">[Stage ${s.stage}] ${s.agent_name}</strong><br/>
          <span>${s.summary}</span>
        </div>`
      ).join('');

      const rubricEl = document.getElementById('rubric-container');
      rubricEl.innerHTML = data.critique_history.map(c => `
        <div class="score-card ${c.qualifies_for_approval ? 'approved' : ''}">
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <strong>Iteration #${c.iteration} (${c.qualifies_for_approval ? 'v2 Approved' : 'v1 Initial Draft'})</strong>
            <span style="font-weight:700; color:${c.qualifies_for_approval ? '#10b981' : '#f59e0b'};">
              ${c.overall_score} / 10.0 ${c.qualifies_for_approval ? '✅ exit_loop(escalate=True)' : '🔄 Revise'}
            </span>
          </div>
          <div style="font-size:0.8rem; color:#94a3b8; margin-top:6px;">
            Tech Depth: <b>${c.technical_depth}</b> | Structure: <b>${c.structural_coherence}</b> |
            Code & Diagrams: <b>${c.code_and_diagrams}</b> | Clarity: <b>${c.prose_clarity}</b>
          </div>
        </div>
      `).join('');

      const dl = document.getElementById('download-link');
      if (data.exported_files && data.exported_files.slug) {
        dl.href = `/api/outputs/${data.exported_files.slug}.md`;
      }
      switchView(currentTab);
    }

    function switchView(tab) {
      currentTab = tab;
      ['published', 'v1', 'blueprint'].forEach(t => {
        document.getElementById('tab-' + t).classList.toggle('active', t === tab);
      });
      if (!currentResult) return;
      const viewer = document.getElementById('manuscript-viewer');
      if (tab === 'published') {
        viewer.textContent = currentResult.published_manuscript;
      } else if (tab === 'v1') {
        viewer.textContent = (currentResult.draft_versions[0] || {}).content || '';
      } else {
        viewer.textContent = currentResult.manuscript_blueprint;
      }
    }

    function copyActiveMarkdown() {
      const text = document.getElementById('manuscript-viewer').textContent;
      navigator.clipboard.writeText(text);
      showToast('Copied active Markdown view to clipboard!');
    }

    window.addEventListener('DOMContentLoaded', async () => {
      await loadPresets();
      await runStudioPipeline();
    });
  </script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
async def studio_index() -> HTMLResponse:
    """Serve the interactive AI Writer Authoring Studio Web UI."""
    return HTMLResponse(content=STUDIO_HTML)


if __name__ == "__main__":
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8082"))
    print(f"🚀 Launching AI Writer Authoring Studio Web UI at http://localhost:{port}")
    uvicorn.run(app, host=host, port=port)
