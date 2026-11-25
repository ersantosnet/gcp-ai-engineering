# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Governance Studio FastAPI application mounting Stage 3 Capstone on 127.0.0.1:8086.

Provides three interactive governance consoles (/policies, /identity, /events) plus /health and
JSON endpoints built on ADK 2.15's `get_fast_api_app(...)`. Uses inline ARIA status/error banners
and safe DOM text updates with zero browser modal dialogs.
"""

from __future__ import annotations

import html
import os
from pathlib import Path
from typing import Any

from adk_lab.sanitizer import sanitize_text
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from google.adk.cli.fast_api import get_fast_api_app
from google.api_core.exceptions import GoogleAPICallError
from google.auth.exceptions import DefaultCredentialsError
from pydantic import BaseModel, Field

if __package__:
    from .data_provider import WORKSHOP_DIR, GovernanceDataProvider
else:
    from data_provider import WORKSHOP_DIR, GovernanceDataProvider

STUDIO_HOST = "127.0.0.1"
STUDIO_PORT = 8086
MOUNTED_AGENT_NAME = "l07_2_capstone_governed_data_agent"
CAPSTONE_AGENT_DIR = WORKSHOP_DIR / "m07_quality_and_capstone" / MOUNTED_AGENT_NAME


class ScreenTurnRequest(BaseModel):
    """Request payload for `POST /api/policies/screen`."""

    prompt: str = Field(..., min_length=1, max_length=4000)
    tool_output: str = Field(default="", max_length=8000)


def _render_shell(title: str, active_path: str, body_html: str) -> str:
    """Render shared Governance Studio HTML layout with inline ARIA status and error banners."""
    nav_items = [
        ("/", "Overview"),
        ("/policies", "Policy Decisions"),
        ("/identity", "Identity & Registry"),
        ("/events", "agent_events Timeline"),
    ]
    nav_links = "".join(
        f'<a href="{href}" class="nav-link{" active" if href == active_path else ""}">{html.escape(label)}</a>'
        for href, label in nav_items
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(title)} — Governance Studio</title>
  <style>
    :root {{ --bg: #0f172a; --card: #1e293b; --fg: #f8fafc; --muted: #94a3b8; --accent: #38bdf8; --ok: #22c55e; --warn: #f59e0b; --err: #ef4444; }}
    body {{ margin: 0; font-family: system-ui, -apple-system, sans-serif; background: var(--bg); color: var(--fg); line-height: 1.5; }}
    header {{ background: #020617; padding: 1rem 2rem; border-bottom: 1px solid #334155; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 1rem; }}
    nav {{ display: flex; gap: 0.75rem; flex-wrap: wrap; }}
    .nav-link {{ color: var(--muted); text-decoration: none; padding: 0.4rem 0.8rem; border-radius: 6px; border: 1px solid transparent; }}
    .nav-link.active, .nav-link:hover {{ color: var(--fg); border-color: var(--accent); background: #0f172a; }}
    main {{ max-width: 1120px; margin: 1.5rem auto; padding: 0 1.5rem 3rem; }}
    .card {{ background: var(--card); border: 1px solid #334155; border-radius: 10px; padding: 1.25rem; margin-bottom: 1.25rem; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 1rem; }}
    .banner-status {{ display: none; padding: 0.75rem 1rem; border-radius: 8px; background: #064e3b; border: 1px solid var(--ok); margin-bottom: 1rem; }}
    .banner-error {{ display: none; padding: 0.75rem 1rem; border-radius: 8px; background: #7f1d1d; border: 1px solid var(--err); margin-bottom: 1rem; }}
    .banner-visible {{ display: block; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.92rem; }}
    th, td {{ text-align: left; padding: 0.6rem; border-bottom: 1px solid #334155; vertical-align: top; }}
    th {{ color: var(--accent); }}
    textarea, input {{ width: 100%; box-sizing: border-box; background: #0f172a; color: var(--fg); border: 1px solid #475569; border-radius: 6px; padding: 0.6rem; margin: 0.35rem 0 0.75rem; }}
    button {{ background: var(--accent); color: #020617; font-weight: 600; border: none; border-radius: 6px; padding: 0.55rem 1rem; cursor: pointer; }}
    .badge {{ display: inline-block; padding: 0.15rem 0.5rem; border-radius: 999px; font-size: 0.8rem; font-weight: 600; background: #334155; }}
    .badge-block {{ background: #991b1b; color: #fee2e2; }}
    .badge-deid {{ background: #92400e; color: #fef3c7; }}
    .badge-ok {{ background: #166534; color: #dcfce7; }}
    code {{ background: #020617; padding: 0.15rem 0.35rem; border-radius: 4px; font-size: 0.88rem; }}
  </style>
</head>
<body>
  <header>
    <div>
      <strong>TheLook Governance Studio</strong>
      <span class="badge">127.0.0.1:8086</span>
    </div>
    <nav>{nav_links}</nav>
  </header>
  <main>
    <div id="status-banner" class="banner-status" role="status" aria-live="polite"></div>
    <div id="error-banner" class="banner-error" role="alert" aria-live="assertive"></div>
    {body_html}
  </main>
</body>
</html>"""


def _verdict_badge(verdict: str) -> str:
    css = "badge-ok"
    if verdict.startswith("BLOCK"):
        css = "badge-block"
    elif verdict == "DEIDENTIFY_SDP":
        css = "badge-deid"
    return f'<span class="badge {css}">{html.escape(verdict)}</span>'


def _screening_widget_html() -> str:
    return """
<section class="card">
  <h2>Live Turn Screening Tester (Cloud DLP First -&gt; Regional Model Armor)</h2>
  <p>Repository blueprint rule: Cloud DLP masks PII in tool outputs before Regional Model Armor screens payloads.</p>
  <form id="screen-form">
    <label for="screen-prompt">User Input</label>
    <textarea id="screen-prompt" rows="2">Summarize Outerwear &amp; Coats revenue from TheLook.</textarea>
    <label for="screen-tool">Tool Output Payload (optional)</label>
    <textarea id="screen-tool" rows="2">{"category": "Outerwear &amp; Coats", "vip_contact": "buyer-vip@thelook-example.com"}</textarea>
    <button type="submit">Run Governed Screening</button>
  </form>
  <pre id="screen-result" style="white-space: pre-wrap; margin-top: 0.75rem;"></pre>
</section>
<script>
(function() {
  const form = document.getElementById("screen-form");
  const statusEl = document.getElementById("status-banner");
  const errorEl = document.getElementById("error-banner");
  const outEl = document.getElementById("screen-result");
  if (!form) return;
  form.addEventListener("submit", async function(ev) {
    ev.preventDefault();
    statusEl.className = "banner-status";
    errorEl.className = "banner-error";
    try {
      const resp = await fetch("/api/policies/screen", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({
          prompt: document.getElementById("screen-prompt").value,
          tool_output: document.getElementById("screen-tool").value
        })
      });
      const data = await resp.json();
      if (!resp.ok) {
        errorEl.textContent = "Screening failed: " + (data.detail || resp.statusText);
        errorEl.className = "banner-error banner-visible";
        return;
      }
      statusEl.textContent = "Verdict " + data.verdict + " at stage " + data.stage + " (DLP findings: " + data.dlp_findings + ")";
      statusEl.className = "banner-status banner-visible";
      outEl.textContent = JSON.stringify(data, null, 2);
    } catch (err) {
      errorEl.textContent = "Network error while screening turn: " + String(err);
      errorEl.className = "banner-error banner-visible";
    }
  });
})();
</script>"""


def create_app(*, agents_dir: Path | None = None, offline: bool | None = None) -> FastAPI:
    """Create the Governance Studio FastAPI app mounting the Stage 3 Capstone ADK App."""
    target_dir = agents_dir or CAPSTONE_AGENT_DIR
    provider = GovernanceDataProvider(offline=offline)

    # Keep bind_host unset here so Starlette TestClient (Host: testserver) works cleanly;
    # uvicorn binds strictly to STUDIO_HOST ("127.0.0.1") in main().
    studio_app = get_fast_api_app(
        agents_dir=str(target_dir),
        web=False,
        session_service_uri="memory://",
        artifact_service_uri="memory://",
        memory_service_uri="memory://",
        use_local_storage=False,
        host=STUDIO_HOST,
        port=STUDIO_PORT,
    )
    studio_app.state.governance_provider = provider
    studio_app.router.routes = [
        r for r in studio_app.router.routes if getattr(r, "path", None) != "/health"
    ]

    @studio_app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "governance-studio",
            "host": STUDIO_HOST,
            "port": STUDIO_PORT,
            "mounted_agent": MOUNTED_AGENT_NAME,
            "mode": "offline" if provider.is_offline else "live",
        }

    @studio_app.get("/api/policies")
    def api_policies() -> dict[str, Any]:
        return provider.get_policies_payload()

    @studio_app.post("/api/policies/screen")
    async def api_policies_screen(body: ScreenTurnRequest) -> dict[str, Any]:
        try:
            return await provider.screen_turn(prompt=body.prompt, tool_output=body.tool_output)
        except (GoogleAPICallError, DefaultCredentialsError) as exc:
            raise HTTPException(
                status_code=503,
                detail=sanitize_text(
                    f"Live governance screening unavailable: {type(exc).__name__}",
                    project_id=os.getenv("GOOGLE_CLOUD_PROJECT"),
                ),
            ) from exc

    @studio_app.get("/api/identity")
    def api_identity() -> dict[str, Any]:
        return provider.get_identity_payload()

    @studio_app.get("/api/events")
    def api_events(event_type: str | None = Query(default=None)) -> dict[str, Any]:
        return provider.get_events_payload(event_type=event_type)

    @studio_app.get("/", response_class=HTMLResponse)
    def overview_page() -> HTMLResponse:
        pol = provider.get_policies_payload()
        ident = provider.get_identity_payload()
        ev = provider.get_events_payload()
        body = f"""
<section class="grid">
  <div class="card"><h3>Mounted Capstone</h3><p><code>{html.escape(MOUNTED_AGENT_NAME)}</code></p><p>Mode: <strong>{html.escape(pol['mode'])}</strong></p></div>
  <div class="card"><h3>Policy Decisions</h3><p><strong>{len(pol['decisions'])}</strong> recorded turns</p><p><a href="/policies" style="color:#38bdf8;">Open Policy View -&gt;</a></p></div>
  <div class="card"><h3>Agent Identity</h3><p><code>{html.escape(ident['identity_type'])}</code></p><p><a href="/identity" style="color:#38bdf8;">Open Identity &amp; Registry -&gt;</a></p></div>
  <div class="card"><h3>Telemetry Table</h3><p><code>{html.escape(ev['table_id'])}</code> ({len(ev['events'])} events)</p><p><a href="/events" style="color:#38bdf8;">Open Events Timeline -&gt;</a></p></div>
</section>
{_screening_widget_html()}"""
        return HTMLResponse(_render_shell("Overview", "/", body))

    @studio_app.get("/policies", response_class=HTMLResponse)
    def policies_page() -> HTMLResponse:
        pol = provider.get_policies_payload()
        rows = "".join(
            f"<tr><td>{html.escape(str(d['turn_id']))}</td>"
            f"<td>{_verdict_badge(str(d['verdict']))}</td>"
            f"<td><code>{html.escape(str(d['stage']))}</code></td>"
            f"<td>{int(d['dlp_findings'])}</td>"
            f"<td>{html.escape(str(d['prompt_preview']))}</td>"
            f"<td><code>{html.escape(str(d['tool_output_preview']))}</code></td></tr>"
            for d in pol["decisions"]
        )
        body = f"""
<section class="card">
  <h1>Policy Decisions per Turn</h1>
  <p><strong>Repository Blueprint Rule:</strong> {html.escape(pol['repo_rule'])} | Regional Endpoint: <code>{html.escape(pol['regional_endpoint'])}</code> | Floor Settings Mutated: <code>{pol['floor_settings_mutated']}</code></p>
  <table>
    <thead><tr><th>Turn</th><th>Verdict</th><th>Stage</th><th>DLP Findings</th><th>Input Preview</th><th>Masked Tool Output</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
</section>
{_screening_widget_html()}"""
        return HTMLResponse(_render_shell("Policy Decisions", "/policies", body))

    @studio_app.get("/identity", response_class=HTMLResponse)
    def identity_page() -> HTMLResponse:
        ident = provider.get_identity_payload()
        gw = ident["gateway"]
        role_items = "".join(f"<li><code>{html.escape(r)}</code></li>" for r in ident["required_iam_roles"])
        binding_rows = "".join(
            f"<tr><td><code>{html.escape(b['source_urn'])}</code></td>"
            f"<td><code>{html.escape(b['target_urn'])}</code></td>"
            f"<td>{html.escape(', '.join(b['scopes']))}</td></tr>"
            for b in ident["registry_bindings"]
        )
        body = f"""
<section class="card">
  <h1>Identity, Agent Registry &amp; Agent Gateway Bindings</h1>
  <p><strong>Identity Type:</strong> <code>{html.escape(ident['identity_type'])}</code></p>
  <p><strong>SPIFFE Principal:</strong> <code>{html.escape(ident['spiffe_principal'])}</code></p>
  <h3>Least-Privilege IAM Roles</h3>
  <ul>{role_items}</ul>
</section>
<section class="card">
  <h2>Agent Registry URN Bindings</h2>
  <table>
    <thead><tr><th>Source Agent URN</th><th>Target MCP URN</th><th>Scopes</th></tr></thead>
    <tbody>{binding_rows}</tbody>
  </table>
</section>
<section class="card">
  <h2>Agent Gateway Constraints (Preview Dry-Run)</h2>
  <ul>
    <li>Ingress (<code>{html.escape(gw['ingress_path'])}</code>): max <strong>{gw['ingress_max_content_authz']}</strong> <code>CONTENT_AUTHZ</code> policy.</li>
    <li>Egress (<code>{html.escape(gw['egress_path'])}</code>): max <strong>{gw['egress_max_custom_authz']}</strong> custom authz policies (<code>extProcMode={html.escape(gw['egress_ext_proc_mode'])}</code>, order guaranteed: <code>{gw['egress_order_guaranteed']}</code>).</li>
    <li>Semantic Governance: <code>{html.escape(gw['nlc_language'])}</code> in <code>{html.escape(gw['nlc_mode'])}</code> mode (zero CEL).</li>
  </ul>
</section>"""
        return HTMLResponse(_render_shell("Identity & Registry", "/identity", body))

    @studio_app.get("/events", response_class=HTMLResponse)
    def events_page(event_type: str | None = Query(default=None)) -> HTMLResponse:
        ev_data = provider.get_events_payload(event_type=event_type)
        filter_links = " ".join(
            f'<a class="nav-link{" active" if (event_type or "ALL").upper() == f else ""}" href="/events?event_type={f}">{f}</a>'
            for f in ("ALL", "LLM_RESPONSE", "TOOL_COMPLETED", "MODEL_ARMOR_DECISION")
        )
        rows = "".join(
            f"<tr><td>{html.escape(str(e['timestamp']))}</td>"
            f"<td><code>{html.escape(str(e['event_id']))}</code></td>"
            f"<td><code>{html.escape(str(e['event_type']))}</code></td>"
            f"<td>{html.escape(str(e['agent']))}</td>"
            f"<td>{int(e['latency_ms'])} ms</td>"
            f"<td>{html.escape(str(e['status']))}</td>"
            f"<td>{html.escape(str(e['error_message']))}</td></tr>"
            for e in ev_data["events"]
        )
        body = f"""
<section class="card">
  <h1><code>{html.escape(ev_data['dataset_id'])}.{html.escape(ev_data['table_id'])}</code> Telemetry Timeline</h1>
  <p><code>ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS</code>: <code>{str(ev_data['trace_content_capture']).lower()}</code></p>
  <nav style="margin-bottom: 1rem;">{filter_links}</nav>
  <table>
    <thead><tr><th>Timestamp</th><th>Event ID</th><th>Event Type</th><th>Agent</th><th>Latency</th><th>Status</th><th>Details</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
</section>"""
        return HTMLResponse(_render_shell("agent_events Timeline", "/events", body))

    return studio_app


app = create_app()


def main() -> None:
    """Launch Governance Studio strictly on loopback 127.0.0.1:8086."""
    import uvicorn

    port = int(os.getenv("GOVERNANCE_STUDIO_PORT", "").strip() or str(STUDIO_PORT))
    print(f"Governance Studio listening on http://{STUDIO_HOST}:{port}")
    uvicorn.run(create_app(), host=STUDIO_HOST, port=port)


if __name__ == "__main__":
    main()
