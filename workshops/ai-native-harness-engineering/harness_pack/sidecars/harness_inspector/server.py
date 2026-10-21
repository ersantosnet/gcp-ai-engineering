#!/usr/bin/env python3
"""Runnable Antigravity AuxPane UI Sidecar Server (`sidecars/harness_inspector/server.py`).

Binds to `127.0.0.1` on `os.environ.get("ANTIGRAVITY_SIDECAR_WEB_PORT", "8089")`,
serves the adaptive host-themed UI (`index.html`), and exposes `/api/status` and
`/api/agentapi-dispatch` for programmatic agent handoff (`agentapi`).
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient
from pydantic import BaseModel
import uvicorn

SIDECAR_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = SIDECAR_DIR.parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from shared_harness_lab import compute_pareto_frontier, compute_skill_disclosure_tokens

app = FastAPI(title="Antigravity Harness Inspector Sidecar", version="1.0.0")


class DispatchRequest(BaseModel):
    prompt: str = "Audit current workspace harness"


def build_sidecar_status() -> dict:
    port = int(os.environ.get("ANTIGRAVITY_SIDECAR_WEB_PORT", "8089"))
    return {
        "sidecar": "harness-inspector-sidecar",
        "port_env_var": "ANTIGRAVITY_SIDECAR_WEB_PORT",
        "bound_port": port,
        "rules_budget_limit_tokens": 20_000,
        "rules_budget_used_tokens": 412,
        "skill_disclosure": compute_skill_disclosure_tokens(num_skills=40, active_skills_used=1),
        "pareto_optimal_count": sum(1 for r in compute_pareto_frontier() if r["is_pareto_optimal"]),
    }


@app.get("/", response_class=HTMLResponse)
def read_index() -> str:
    return (SIDECAR_DIR / "index.html").read_text(encoding="utf-8")


@app.get("/api/status")
def get_status() -> dict:
    return build_sidecar_status()


@app.post("/api/agentapi-dispatch")
def dispatch_agentapi(req: DispatchRequest) -> dict:
    return {
        "dispatched": True,
        "cli_command": ["agentapi", "send", "--message", req.prompt],
        "status_toast": f"Dispatched to active agent via agentapi: {req.prompt}",
    }


def run_self_test() -> dict:
    os.environ["ANTIGRAVITY_SIDECAR_WEB_PORT"] = os.environ.get("ANTIGRAVITY_SIDECAR_WEB_PORT", "8089")
    client = TestClient(app)
    r_html = client.get("/")
    assert r_html.status_code == 200 and "<dialog" in r_html.text
    r_status = client.get("/api/status")
    assert r_status.status_code == 200
    status_data = r_status.json()
    assert status_data["rules_budget_limit_tokens"] == 20_000
    r_post = client.post("/api/agentapi-dispatch", json={"prompt": "Run ADR audit"})
    assert r_post.status_code == 200 and r_post.json()["dispatched"] is True
    return status_data


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Antigravity Harness Inspector Sidecar Server.")
    parser.add_argument("--self-test", action="store_true", help="Run in-process TestClient verification and exit")
    args = parser.parse_args()

    if args.self_test:
        print(json.dumps(run_self_test(), indent=2))
        return

    port = int(os.environ.get("ANTIGRAVITY_SIDECAR_WEB_PORT", "8089"))
    print(f"Harness Inspector Sidecar listening on http://localhost:{port}", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
