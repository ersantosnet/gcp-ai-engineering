#!/usr/bin/env python3
"""SpecForge AI-Native Architecture Studio (`04_capstone.../app/server.py`).

Binds to `127.0.0.1:8088` (configurable via `SPECFORGE_PORT`) for Cloudtop VS Code
Remote SSH automatic port forwarding. Integrates:
1. 8-Primitive Decision Matrix Scorer (`/api/primitives/score`)
2. Multi-Objective Pareto Architecture Explorer (`/api/pareto/recommend`)
3. Live Antigravity 6-Event Hook & Progressive `SKILL.md` Playground (`/api/harness/simulate-hook`, `/api/harness/skills`)
4. Dual-Transport `FastMCP` Inspector (`/api/mcp/inspect`)
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.testclient import TestClient
from pydantic import BaseModel
import uvicorn

APP_DIR = Path(__file__).resolve().parent
STATIC_DIR = APP_DIR / "static"
WORKSHOP_ROOT = APP_DIR.parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from shared_harness_lab import (
    EIGHT_PRIMITIVES,
    benchmark_cli_skills_mcp,
    compute_pareto_frontier,
    compute_skill_disclosure_tokens,
    recommend_architecture,
    score_8_primitives,
    validate_skill_directory,
)

app = FastAPI(
    title="SpecForge AI-Native Architecture Studio",
    version="1.0.0",
    description="Interactive Capstone Workbench for AI-Native Architecture, Skills, Antigravity Harness & MCP.",
)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class ParetoRequest(BaseModel):
    max_p99_latency_ms: float = 2000.0
    max_monthly_cost_usd: float = 350.0
    min_pass_rate: float = 0.96
    require_open_ended_reasoning: bool = True


class PrimitiveScoreRequest(BaseModel):
    requires_hard_block: bool = True
    cross_org_auth: bool = False
    repeatable_sop: bool = True
    pure_algorithmic_task: bool = False
    parallel_isolation_needed: bool = False


class HookSimRequest(BaseModel):
    event_name: str = "PreToolUse"
    tool_name: str = "run_command"
    command_or_content: str = "bq query 'DROP TABLE prod.accounts'"


@app.get("/", response_class=HTMLResponse)
def serve_root() -> str:
    return (STATIC_DIR / "index.html").read_text(encoding="utf-8")


@app.get("/api/overview")
def get_overview() -> dict[str, Any]:
    skills_root = WORKSHOP_ROOT / "harness_pack" / "skills"
    skills = [
        validate_skill_directory(p).__dict__
        for p in sorted(skills_root.iterdir())
        if p.is_dir()
    ]
    return {
        "studio": "SpecForge AI-Native Architecture Studio",
        "eight_primitives": EIGHT_PRIMITIVES,
        "four_way_benchmark": benchmark_cli_skills_mcp(),
        "skill_disclosure": compute_skill_disclosure_tokens(40, 1),
        "installed_skills": skills,
        "pareto_frontier": compute_pareto_frontier(),
    }


@app.post("/api/pareto/recommend")
def api_recommend_pareto(req: ParetoRequest) -> dict[str, Any]:
    return recommend_architecture(
        max_p99_latency_ms=req.max_p99_latency_ms,
        max_monthly_cost_usd=req.max_monthly_cost_usd,
        min_pass_rate=req.min_pass_rate,
        require_open_ended_reasoning=req.require_open_ended_reasoning,
    )


@app.post("/api/primitives/score")
def api_score_primitives(req: PrimitiveScoreRequest) -> dict[str, Any]:
    ranked = score_8_primitives(
        requires_hard_block=req.requires_hard_block,
        cross_org_auth=req.cross_org_auth,
        repeatable_sop=req.repeatable_sop,
        pure_algorithmic_task=req.pure_algorithmic_task,
        parallel_isolation_needed=req.parallel_isolation_needed,
    )
    return {"ranked_primitives": ranked}


@app.post("/api/harness/simulate-hook")
def api_simulate_hook(req: HookSimRequest) -> dict[str, Any]:
    hook_dir = WORKSHOP_ROOT / "harness_pack" / "hook_scripts"
    if req.event_name in {"SessionStart", "PreInvocation"}:
        script = hook_dir / "session_context_primer.py"
        payload = {"hookEventName": req.event_name, "cwd": "/workspace", "turnIndex": 1}
    elif req.event_name == "PreToolUse":
        script = hook_dir / "pre_tool_guard.py"
        payload = {
            "hookEventName": "PreToolUse",
            "toolName": req.tool_name,
            "toolInput": {"CommandLine": req.command_or_content, "Content": req.command_or_content},
        }
    elif req.event_name == "PostToolUse":
        script = hook_dir / "post_tool_sensor.py"
        payload = {
            "hookEventName": "PostToolUse",
            "toolName": "write_file",
            "toolInput": {"Path": "demo_ui.js", "Content": req.command_or_content},
            "toolResponse": "Created file.",
        }
    else:
        script = hook_dir / "stop_dod_gate.py"
        payload = {
            "hookEventName": req.event_name,
            "testsVerified": False,
            "unverifiedChanges": True,
            "stopHookActive": False,
        }

    out = subprocess.check_output(
        [sys.executable, str(script)],
        input=json.dumps(payload),
        text=True,
        timeout=5,
    )
    return {
        "event": req.event_name,
        "input_payload": payload,
        "hook_stdout": json.loads(out),
    }


@app.get("/api/mcp/inspect")
def api_inspect_mcp() -> dict[str, Any]:
    mcp_script = WORKSHOP_ROOT / "harness_pack" / "mcp_server" / "server.py"
    out = subprocess.check_output([sys.executable, str(mcp_script), "--self-test"], text=True, timeout=10)
    return json.loads(out)


def run_self_test() -> dict[str, Any]:
    client = TestClient(app)
    r_root = client.get("/")
    assert r_root.status_code == 200 and "SpecForge" in r_root.text
    r_ov = client.get("/api/overview")
    assert r_ov.status_code == 200 and len(r_ov.json()["eight_primitives"]) == 8
    r_par = client.post(
        "/api/pareto/recommend",
        json={"max_p99_latency_ms": 2000.0, "max_monthly_cost_usd": 300.0, "min_pass_rate": 0.96},
    )
    assert r_par.status_code == 200
    r_prim = client.post("/api/primitives/score", json={"requires_hard_block": True, "repeatable_sop": True})
    assert r_prim.status_code == 200 and r_prim.json()["ranked_primitives"][0]["id"] == "lifecycle_hook"
    r_hook = client.post(
        "/api/harness/simulate-hook",
        json={"event_name": "PreToolUse", "tool_name": "run_command", "command_or_content": "DROP TABLE users"},
    )
    assert r_hook.status_code == 200 and r_hook.json()["hook_stdout"]["decision"] == "deny"
    r_mcp = client.get("/api/mcp/inspect")
    assert r_mcp.status_code == 200 and r_mcp.json()["federated_abac"] == "ALLOW"
    return {
        "status": "PASS",
        "recommended_arch": r_par.json()["recommended"]["arch_id"],
        "top_primitive": r_prim.json()["ranked_primitives"][0]["id"],
        "hook_decision": r_hook.json()["hook_stdout"]["decision"],
        "mcp_abac": r_mcp.json()["federated_abac"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="SpecForge AI-Native Architecture Studio Server")
    parser.add_argument("--self-test", action="store_true", help="Run headless FastAPI TestClient suite and exit")
    parser.add_argument("--port", type=int, default=int(os.environ.get("SPECFORGE_PORT", "8088")))
    args = parser.parse_args()

    if args.self_test:
        print(json.dumps(run_self_test(), indent=2))
        return

    print(f"SpecForge AI-Native Architecture Studio running at http://localhost:{args.port}", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="info")


if __name__ == "__main__":
    main()
