# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Stage 4 Production Ops Console FastAPI application (127.0.0.1:8087).

Built directly on ADK 2.15 `get_fast_api_app(...)` mounting `reference_app/`.
Uses loopback binding only (`127.0.0.1:8087`), inline accessible status banners
(`role="status"` and `role="alert"`), and zero native browser blocking dialogs.
"""

from __future__ import annotations

import argparse
import html
import os
import re
from pathlib import Path
from typing import Any, Literal

import uvicorn
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from google.adk.cli.fast_api import get_fast_api_app
from starlette.exceptions import HTTPException as StarletteHTTPException

from .data_provider import (
    CONSOLE_DIR,
    REFERENCE_APP_DIR,
    WORKSHOP_DIR,
    load_cost_summary,
    load_deployment_status,
    load_eval_summary,
    load_trace_summary,
)

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8087
_SAFE_AGENT_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")

_BASE_CSS = """
:root {
  color-scheme: light dark;
  --bg: #f8fafc;
  --surface: #ffffff;
  --text: #0f172a;
  --muted: #475569;
  --border: #cbd5e1;
  --accent: #1d4ed8;
  --ok-bg: #dcfce7;
  --ok-fg: #166534;
  --warn-bg: #fef3c7;
  --warn-fg: #92400e;
  --err-bg: #fee2e2;
  --err-fg: #991b1b;
}
body {
  margin: 0;
  font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
  background: var(--bg);
  color: var(--text);
  line-height: 1.5;
}
header {
  background: var(--surface);
  border-bottom: 1px solid var(--border);
  padding: 1rem 1.5rem;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}
nav a {
  margin-right: 1rem;
  color: var(--accent);
  text-decoration: none;
  font-weight: 600;
}
nav a:hover { text-decoration: underline; }
main { max-width: 1120px; margin: 1.5rem auto; padding: 0 1.25rem 2.5rem; }
.banner {
  border-radius: 8px;
  padding: 0.75rem 1rem;
  margin-bottom: 1rem;
  border: 1px solid var(--border);
  background: var(--surface);
}
.banner-ok { background: var(--ok-bg); color: var(--ok-fg); border-color: #86efac; }
.banner-warn { background: var(--warn-bg); color: var(--warn-fg); border-color: #fcd34d; }
.banner-err { background: var(--err-bg); color: var(--err-fg); border-color: #fca5a5; }
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 1rem;
  margin: 1rem 0 1.5rem;
}
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 1rem 1.25rem;
}
.card h3 { margin: 0 0 0.4rem; font-size: 0.95rem; color: var(--muted); }
.metric { font-size: 1.6rem; font-weight: 700; margin: 0.25rem 0; }
table {
  width: 100%;
  border-collapse: collapse;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  overflow: hidden;
  margin: 1rem 0;
}
th, td {
  text-align: left;
  padding: 0.65rem 0.85rem;
  border-bottom: 1px solid var(--border);
  font-size: 0.92rem;
}
th { background: #f1f5f9; color: #0f172a; }
code { background: #e2e8f0; color: #0f172a; padding: 0.1rem 0.35rem; border-radius: 4px; font-size: 0.88em; }
button {
  background: var(--accent);
  color: #ffffff;
  border: none;
  border-radius: 6px;
  padding: 0.5rem 0.9rem;
  font-weight: 600;
  cursor: pointer;
}
button:hover { opacity: 0.92; }
.badge {
  display: inline-block;
  padding: 0.15rem 0.5rem;
  border-radius: 999px;
  font-size: 0.8rem;
  font-weight: 600;
  background: var(--ok-bg);
  color: var(--ok-fg);
}
.badge-warn { background: var(--warn-bg); color: var(--warn-fg); }
.badge-err { background: var(--err-bg); color: var(--err-fg); }
"""

_CLIENT_REFRESH_JS = """
async function refreshOpsSummary(endpoint, label) {
  const statusEl = document.getElementById("ops-status");
  const errEl = document.getElementById("ops-alert");
  if (statusEl) {
    statusEl.textContent = "Refreshing " + label + "...";
  }
  try {
    const resp = await fetch(endpoint, { headers: { "Accept": "application/json" } });
    if (!resp.ok) {
      if (errEl) {
        errEl.textContent = "Refresh failed with HTTP " + resp.status + " for " + endpoint;
        errEl.className = "banner banner-err";
      }
      return;
    }
    const payload = await resp.json();
    if (statusEl) {
      statusEl.textContent = "Live snapshot refreshed (" + label + "): " + Object.keys(payload).join(", ");
      statusEl.className = "banner banner-ok";
    }
    if (errEl) {
      errEl.textContent = "No active operational incidents detected.";
      errEl.className = "banner";
    }
  } catch (_err) {
    if (errEl) {
      errEl.textContent = "Network error while refreshing " + endpoint + ".";
      errEl.className = "banner banner-err";
    }
  }
}
"""


def _esc(val: Any) -> str:
    return html.escape(str(val), quote=True)


def _render_page(
    *,
    title: str,
    body_html: str,
    status_message: str,
    alert_message: str = "No active operational incidents detected.",
    alert_class: str = "banner",
    refresh_endpoint: str = "/api/deployments",
    refresh_label: str = "deployments",
) -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{_esc(title)} — ADK Production Ops Console</title>
  <style>{_BASE_CSS}</style>
</head>
<body>
  <header>
    <div>
      <strong>TheLook Stage 4 — ADK Production Ops Console</strong>
      <span class="badge">127.0.0.1:8087</span>
    </div>
    <nav aria-label="Ops Console Navigation">
      <a href="/">Overview</a>
      <a href="/deployments">Deployments</a>
      <a href="/evals">Evaluations</a>
      <a href="/traces">Cloud Trace</a>
      <a href="/costs">FinOps Costs</a>
      <button type="button" onclick="refreshOpsSummary('{_esc(refresh_endpoint)}', '{_esc(refresh_label)}')">Refresh Snapshot</button>
    </nav>
  </header>
  <main>
    <h1>{_esc(title)}</h1>
    <div id="ops-status" role="status" aria-live="polite" class="banner banner-ok">{_esc(status_message)}</div>
    <div id="ops-alert" role="alert" class="{_esc(alert_class)}">{_esc(alert_message)}</div>
    {body_html}
  </main>
  <script>{_CLIENT_REFRESH_JS}</script>
</body>
</html>
"""


def _resolve_agents_dir(agents_dir: Path | None) -> Path:
    if agents_dir is not None:
        return Path(agents_dir).resolve()
    if REFERENCE_APP_DIR.is_dir():
        return REFERENCE_APP_DIR.resolve()
    return CONSOLE_DIR.resolve()


def create_app(
    *,
    agents_dir: Path | None = None,
    workshop_dir: Path | None = None,
    otel_to_cloud: bool | None = None,
) -> FastAPI:
    """Build the Stage 4 Ops Console FastAPI application atop ADK `get_fast_api_app`.

    Leaves `bind_host=None` inside `get_fast_api_app` so Starlette `TestClient`
    (`Host: testserver`) succeeds, while `uvicorn.run` binds strictly to `127.0.0.1:8087`.
    """
    resolved_ws = Path(workshop_dir).resolve() if workshop_dir is not None else WORKSHOP_DIR
    resolved_agents = _resolve_agents_dir(agents_dir)
    if otel_to_cloud is None:
        otel_flag = os.environ.get("OPS_CONSOLE_OTEL_TO_CLOUD", "false").strip().lower() in {
            "1",
            "true",
            "yes",
        }
    else:
        otel_flag = bool(otel_to_cloud)

    app = get_fast_api_app(
        agents_dir=str(resolved_agents),
        web=False,
        session_service_uri="memory://",
        artifact_service_uri="memory://",
        memory_service_uri="memory://",
        use_local_storage=False,
        host=DEFAULT_HOST,
        port=DEFAULT_PORT,
        otel_to_cloud=otel_flag,
    )

    @app.exception_handler(StarletteHTTPException)
    async def _http_exception_handler(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
        detail = exc.detail if isinstance(exc.detail, str) else "Request failed."
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": detail, "status_code": exc.status_code},
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_exception_handler(_request: Request, _exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={"error": "Invalid query parameter or request payload.", "status_code": 422},
        )

    app.router.routes = [
        route for route in app.router.routes if getattr(route, "path", None) != "/health"
    ]

    @app.get("/health")
    def health() -> dict[str, Any]:
        capture_env = os.environ.get("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS", "false").strip().lower()
        return {
            "status": "ok",
            "service": "google-adk-agentcli-ops-console",
            "host": DEFAULT_HOST,
            "port": DEFAULT_PORT,
            "data_mode": "synthetic",
            "privacy_span_capture": capture_env in {"true", "1", "yes", "on"},
            "reference_app_mounted": (resolved_ws / "reference_app").is_dir(),
        }

    @app.get("/api/deployments")
    def api_deployments(
        target: Literal["agent_runtime", "cloud_run", "gke"] | None = Query(default=None),
    ) -> dict[str, Any]:
        return load_deployment_status(workshop_dir=resolved_ws, target_filter=target)

    @app.get("/api/evals")
    def api_evals() -> dict[str, Any]:
        return load_eval_summary(workshop_dir=resolved_ws)

    @app.get("/api/traces")
    def api_traces(
        status: Literal["OK", "ERROR"] | None = Query(default=None),
    ) -> dict[str, Any]:
        return load_trace_summary(workshop_dir=resolved_ws, status_filter=status)

    @app.get("/api/costs")
    def api_costs(
        agent: str | None = Query(default=None, min_length=1, max_length=64),
    ) -> dict[str, Any]:
        if agent is not None and not _SAFE_AGENT_RE.match(agent):
            raise HTTPException(
                status_code=422,
                detail="Invalid agent filter; use lowercase letters, digits, hyphens, or underscores.",
            )
        return load_cost_summary(workshop_dir=resolved_ws, agent_filter=agent)

    @app.get("/", response_class=HTMLResponse)
    def index() -> HTMLResponse:
        deploys = load_deployment_status(workshop_dir=resolved_ws)
        evals = load_eval_summary(workshop_dir=resolved_ws)
        traces = load_trace_summary(workshop_dir=resolved_ws)
        costs = load_cost_summary(workshop_dir=resolved_ws)

        body = f"""
        <section class="grid">
          <div class="card">
            <h3>Deployment Targets</h3>
            <p class="metric">{len(deploys["targets"])} targets</p>
            <p>Agent Runtime, Cloud Run, GKE (dry-run). Active ledger: {deploys["total_ledger_active"]}.</p>
            <p><a href="/deployments">Open deployment status</a></p>
          </div>
          <div class="card">
            <h3>Latest Eval Quality</h3>
            <p class="metric">{evals["dataset_cases"]} cases</p>
            <p>Online monitor: {evals["online_monitor"]["interval_minutes"]}-min loop at {int(evals["online_monitor"]["sample_rate"] * 100)}% sample rate.</p>
            <p><a href="/evals">Open evaluation scores</a></p>
          </div>
          <div class="card">
            <h3>Cloud Trace &amp; BigQuery</h3>
            <p class="metric">{traces["p95_latency_ms"]} ms P95</p>
            <p>Table: <code>{_esc(traces["bq_table"])}</code> | Flag: <code>{_esc(traces["otel_flag"])}</code>.</p>
            <p><a href="/traces">Open trace explorer links</a></p>
          </div>
          <div class="card">
            <h3>FinOps Spend (USD)</h3>
            <p class="metric">${costs["total_detailed_usd"]:.2f}</p>
            <p>FOCUS Effective: ${costs["total_focus_usd"]:.2f} | Budget: ${costs["budget_usd"]:.2f} ({costs["budget_utilization_pct"]}%).</p>
            <p><a href="/costs">Open cost per agent</a></p>
          </div>
        </section>
        <section class="card">
          <h2>Privacy &amp; Cost Hygiene Guardrails</h2>
          <ul>
            <li><code>ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false</code> prevents raw prompt leakage into Cloud Trace spans.</li>
            <li>GKE Autopilot remains disabled by default (<code>enable_gke_autopilot = false</code>) and validated via dry-run manifests.</li>
            <li>{_esc(costs["storage_cleanup_notice"])}</li>
          </ul>
        </section>
        """
        html_doc = _render_page(
            title="Production Operations Overview",
            body_html=body,
            status_message=f"Ops Console ready on http://{DEFAULT_HOST}:{DEFAULT_PORT} (project={deploys['project_masked']}, region={deploys['resource_region']}).",
            refresh_endpoint="/api/deployments",
            refresh_label="overview",
        )
        return HTMLResponse(content=html_doc)

    @app.get("/deployments", response_class=HTMLResponse)
    def deployments_view() -> HTMLResponse:
        data = load_deployment_status(workshop_dir=resolved_ws)
        rows = []
        for item in data["targets"]:
            badge_cls = "badge" if item["status"] in {"ACTIVE", "READY_HARDENED", "READY_DRY_RUN"} else "badge badge-warn"
            rows.append(
                f"<tr>"
                f"<td><strong>{_esc(item['display_name'])}</strong><br/><code>{_esc(item['target'])}</code></td>"
                f"<td><span class='{badge_cls}'>{_esc(item['status'])}</span></td>"
                f"<td>{_esc(item['region'])} / models: {_esc(item['model_location'])}</td>"
                f"<td><code>{_esc(item['cli_command'])}</code></td>"
                f"<td>{item['ledger_active_count']}</td>"
                f"<td>{'false (safe)' if item['privacy_hardened'] else 'true (review)'}</td>"
                f"</tr>"
            )
        body = f"""
        <p>Multi-target deployment status for <code>reference_app/</code> across Agent Runtime, Cloud Run, and GKE Autopilot (Preview GKE Agent Gateway dry-run).</p>
        <table>
          <thead>
            <tr>
              <th>Target</th>
              <th>Status</th>
              <th>Region / Model Endpoint</th>
              <th>agents-cli 1.15 Command</th>
              <th>Active Ledger</th>
              <th>Span Capture</th>
            </tr>
          </thead>
          <tbody>{''.join(rows)}</tbody>
        </table>
        """
        html_doc = _render_page(
            title="Deployment Status by Target",
            body_html=body,
            status_message=f"Loaded {len(data['targets'])} deployment targets; active teardown ledger entries: {data['total_ledger_active']}.",
            refresh_endpoint="/api/deployments",
            refresh_label="deployments",
        )
        return HTMLResponse(content=html_doc)

    @app.get("/evals", response_class=HTMLResponse)
    def evals_view() -> HTMLResponse:
        data = load_eval_summary(workshop_dir=resolved_ws)
        metric_rows = "".join(
            f"<tr><td><code>{_esc(m['metric'])}</code></td>"
            f"<td>{'OOTB' if m['is_ootb'] else 'Custom'}</td>"
            f"<td>{m['score']:.2f}</td>"
            f"<td>&ge; {m['threshold']:.2f}</td>"
            f"<td><span class='badge'>{_esc(m['status'])}</span></td></tr>"
            for m in data["metrics"]
        )
        cluster_rows = "".join(
            f"<tr><td><code>{_esc(c['cluster_id'])}</code></td>"
            f"<td><code>{_esc(c['metric'])}</code></td>"
            f"<td>{_esc(c['root_cause'])}</td>"
            f"<td>{c['count']}</td>"
            f"<td>{_esc(c['recommended_fix'])}</td></tr>"
            for c in data["failure_clusters"]
        )
        monitor = data["online_monitor"]
        body = f"""
        <p>Latest evaluation scores over <strong>{data['dataset_cases']}</strong> canonical <code>eval_cases</code> and online monitoring via <code>{_esc(monitor['metric_type'])}</code>.</p>
        <table>
          <thead><tr><th>Metric</th><th>Type</th><th>Score</th><th>Threshold</th><th>Status</th></tr></thead>
          <tbody>{metric_rows}</tbody>
        </table>
        <h2>Loss Clusters (<code>agents-cli eval analyze</code>)</h2>
        <table>
          <thead><tr><th>Cluster</th><th>Metric</th><th>Root Cause</th><th>Count</th><th>Action</th></tr></thead>
          <tbody>{cluster_rows}</tbody>
        </table>
        """
        html_doc = _render_page(
            title="Evaluation Scores & Quality Alerts",
            body_html=body,
            status_message=f"OnlineEvaluatorService sampling at {int(monitor['sample_rate'] * 100)}% every {monitor['interval_minutes']} minutes (threshold {monitor['alert_threshold']}).",
            refresh_endpoint="/api/evals",
            refresh_label="evals",
        )
        return HTMLResponse(content=html_doc)

    @app.get("/traces", response_class=HTMLResponse)
    def traces_view() -> HTMLResponse:
        data = load_trace_summary(workshop_dir=resolved_ws)
        trace_rows = []
        for t in data["trace_links"]:
            badge_cls = "badge" if t["status"] == "OK" else "badge badge-err"
            spans = " &rarr; ".join(_esc(s) for s in t["child_spans"])
            trace_rows.append(
                f"<tr>"
                f"<td><code>{_esc(t['trace_id'][:12])}...</code></td>"
                f"<td><code>{_esc(t['otel_span_id'])}</code></td>"
                f"<td>{spans}</td>"
                f"<td>{t['latency_ms']:.1f} ms</td>"
                f"<td><span class='{badge_cls}'>{_esc(t['status'])}</span></td>"
                f"<td><a href='{_esc(t['cloud_trace_url'])}' target='_blank' rel='noopener noreferrer'>Open Cloud Trace</a></td>"
                f"</tr>"
            )
        body = f"""
        <p>Correlated Cloud Trace spans (<code>{_esc(data['otel_flag'])}</code>) and BigQuery <code>{_esc(data['bq_table'])}</code> telemetry. ADK 2.15 span hierarchy: <code>{' &rarr; '.join(_esc(s) for s in data['adk_span_names'])}</code>.</p>
        <table>
          <thead>
            <tr>
              <th>Trace ID</th>
              <th>OTel Span ID</th>
              <th>Span Hierarchy</th>
              <th>Latency</th>
              <th>Status</th>
              <th>Explorer Link</th>
            </tr>
          </thead>
          <tbody>{''.join(trace_rows)}</tbody>
        </table>
        """
        alert_msg = (
            "Prompt capture is OFF (ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false)."
            if not data["capture_message_content_in_spans"]
            else "Warning: Span content capture is enabled."
        )
        html_doc = _render_page(
            title="Cloud Trace & BigQuery agent_events",
            body_html=body,
            status_message=f"Computed P95 latency: {data['p95_latency_ms']} ms across {len(data['trace_links'])} traced invocations.",
            alert_message=alert_msg,
            refresh_endpoint="/api/traces",
            refresh_label="traces",
        )
        return HTMLResponse(content=html_doc)

    @app.get("/costs", response_class=HTMLResponse)
    def costs_view() -> HTMLResponse:
        data = load_cost_summary(workshop_dir=resolved_ws)
        agent_rows = "".join(
            f"<tr><td><code>{_esc(agent_name)}</code></td>"
            f"<td>${vals['detailed_net_usd']:.3f}</td>"
            f"<td>${vals['focus_effective_usd']:.3f}</td></tr>"
            for agent_name, vals in data["by_agent"].items()
        )
        body = f"""
        <p>Per-agent FinOps rollup loaded from <code>{_esc(data['detailed_export_file'])}</code> (Detailed) and <code>{_esc(data['focus_export_file'])}</code> (Preview FOCUS), preserving <code>unattributed</code> rows via <code>LEFT JOIN</code> semantics.</p>
        <table>
          <thead><tr><th>Agent Label</th><th>Detailed Net Cost (USD)</th><th>FOCUS Effective Cost (USD)</th></tr></thead>
          <tbody>{agent_rows}</tbody>
        </table>
        <p><strong>Total Detailed Net:</strong> ${data['total_detailed_usd']:.3f} USD | <strong>Total FOCUS Effective:</strong> ${data['total_focus_usd']:.3f} USD | <strong>Monthly Budget:</strong> ${data['budget_usd']:.2f} USD ({data['budget_utilization_pct']}%)</p>
        """
        html_doc = _render_page(
            title="FinOps Cost per Agent & Teardown Hygiene",
            body_html=body,
            status_message=f"Aggregated {len(data['by_agent'])} agent buckets from synthetic billing exports (including unattributed spend).",
            alert_message=data["storage_cleanup_notice"],
            alert_class="banner banner-warn",
            refresh_endpoint="/api/costs",
            refresh_label="costs",
        )
        return HTMLResponse(content=html_doc)

    return app


app = create_app()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the Stage 4 ADK Production Ops Console.")
    parser.add_argument(
        "--host",
        default=DEFAULT_HOST,
        help="Bind host (loopback only; default: 127.0.0.1).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_PORT,
        help="Bind port (default: 8087).",
    )
    args = parser.parse_args(argv)
    if args.host not in {"127.0.0.1", "localhost", "::1"}:
        raise SystemExit(
            f"Refusing non-loopback bind host {args.host!r}; bind 127.0.0.1 or localhost."
        )
    print(f"Ops Console running at http://{args.host}:{args.port}")
    uvicorn.run(create_app(), host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
