"""Unified Contract, Protocol, Sidecar & Capstone Verifier (`data/verify_all_harness_lessons.py`).

Verifies:
1. All 3 `harness_pack/skills/*` bundles + workspace `.gemini/skills/{repo-notebook-creator,wget-url-extractor}`
   against `agentskills.io` & Skill Registry specs, zip-bomb constraints, executable scripts,
   and installed Google ADK `load_skills_from_dir` / `SkillToolset`.
2. All 6 Antigravity `hooks.json` lifecycle events (`SessionStart`, `PreInvocation`,
   `PreToolUse`, `PostToolUse`, `PostInvocation`, `Stop`) over protojson camelCase stdin/stdout.
3. Runnable AuxPane UI Sidecar (`sidecars/harness_inspector/server.py`) on an ephemeral
   `ANTIGRAVITY_SIDECAR_WEB_PORT` + zero native browser alerts (`alert()`, `confirm()`, `prompt()`).
4. Dual-transport `FastMCP` server (`harness_pack/mcp_server/server.py`) across Tools, Resources, and Prompts.
5. SpecForge AI-Native Architecture Studio FastAPI Capstone (`app/server.py`) when present.
"""

from __future__ import annotations

import json
import os
import re
import socket
import subprocess
import sys
from pathlib import Path

WORKSHOP_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = WORKSHOP_ROOT.parent.parent
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

try:
    from google.adk.skills import load_skills_from_dir
except ImportError:
    from google.adk.skills import load_skill_from_dir

    def load_skills_from_dir(skills_dir: Path) -> list:
        return [
            load_skill_from_dir(p)
            for p in sorted(Path(skills_dir).iterdir())
            if p.is_dir() and ((p / "SKILL.md").exists() or (p / "skill.md").exists())
        ]


from google.adk.tools.skill_toolset import SkillToolset
from shared_harness_lab import (
    CUSTOMIZATION_DOT_DIRS,
    SUBAGENT_MODEL_TIERS,
    ModelCandidateRun,
    classify_customization_path,
    evaluate_best_of_n_candidates,
    recommend_antigravity_best_of_n_pattern,
    validate_skill_archive,
    validate_skill_directory,
)

NATIVE_ALERT_RE = re.compile(r"\b(?:window\.)?(?:alert|confirm|prompt)\s*\(")
INTERNAL_LEAK_RE = re.compile(
    r"(\bjetski\b|(?<![a-zA-Z0-9])_agents\b|(?<![a-zA-Z0-9])_agent\b|\bgoogle3\b|\bpiper\b|\bcitc\b|\bg3doc\b)",
    re.IGNORECASE,
)


def get_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def verify_skills() -> None:
    skills_root = WORKSHOP_ROOT / "harness_pack" / "skills"
    skill_dirs = sorted(p for p in skills_root.iterdir() if p.is_dir())
    assert len(skill_dirs) == 3, f"Expected 3 skills in harness_pack/skills, found {len(skill_dirs)}"

    workspace_skills = [
        REPO_ROOT / ".gemini" / "skills" / "repo-notebook-creator",
        REPO_ROOT / ".gemini" / "skills" / "wget-url-extractor",
    ]
    present_workspace_skills: list[Path] = []
    for sdir in workspace_skills:
        if sdir.is_dir():
            present_workspace_skills.append(sdir)
        else:
            print(f"[SKIP] Private workspace skill absent in clean clone: {sdir.relative_to(REPO_ROOT)}")
    all_targets = [*skill_dirs, *present_workspace_skills]
    for sdir in all_targets:
        rep = validate_skill_directory(sdir)
        assert rep.valid, f"Skill validation failed for {sdir}: {rep.errors}"
        token_cap = 60 if sdir in skill_dirs else 260
        assert rep.level1_metadata_tokens <= token_cap, (
            f"Level-1 metadata too large for {sdir.name} ({rep.level1_metadata_tokens} > {token_cap} tokens)"
        )
        arch = validate_skill_archive(sdir)
        assert arch["valid_archive"], f"Archive check failed for {sdir}: {arch}"

    # Verify executable scripts in harness_pack/skills/*/scripts/*.py
    for script in sorted(skills_root.glob("*/scripts/*.py")):
        out = subprocess.check_output([sys.executable, str(script)], text=True, timeout=10)
        parsed = json.loads(out)
        assert "skill" in parsed, f"Expected JSON with 'skill' key from {script}"

    # Verify ADK SkillToolset integration across harness_pack/skills and .gemini/skills
    loaded_skills = load_skills_from_dir(skills_root)
    assert len(loaded_skills) == 3, f"ADK load_skills_from_dir loaded {len(loaded_skills)} skills"
    gemini_skills_dir = REPO_ROOT / ".gemini" / "skills"
    present_ws_names = {sdir.name for sdir in present_workspace_skills}
    if gemini_skills_dir.is_dir() and present_ws_names:
        ws_loaded = load_skills_from_dir(gemini_skills_dir)
        ws_names = {s.name for s in ws_loaded}
        assert present_ws_names.issubset(ws_names), (
            f"Expected workspace skills in ADK loader, got {sorted(ws_names)}"
        )
    else:
        print("[SKIP] Private .gemini/skills ADK SkillToolset check skipped (absent in clean clone).")
        ws_loaded = []
    toolset = SkillToolset(skills=[*loaded_skills, *ws_loaded])
    assert toolset is not None
    print(f"[PASS] 1. Verified {len(all_targets)} SKILL.md bundles, zip-bomb rules, scripts & ADK SkillToolset.")


def verify_six_event_hooks() -> None:
    hook_dir = WORKSHOP_ROOT / "harness_pack" / "hook_scripts"

    def run_hook(script_name: str, payload: dict) -> dict:
        res = subprocess.run(
            [sys.executable, str(hook_dir / script_name)],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        )
        return json.loads(res.stdout)

    # 1. SessionStart
    r_start = run_hook("session_context_primer.py", {"hookEventName": "SessionStart", "cwd": "/repo"})
    assert "injectSteps" in r_start and len(r_start["injectSteps"]) == 1

    # 2. PreInvocation
    r_pre_inv = run_hook("session_context_primer.py", {"hookEventName": "PreInvocation", "turnIndex": 2})
    assert "injectSteps" in r_pre_inv

    # 3. PreToolUse (deny destructive SQL, deny secret, allow+overwrite env wrapper)
    r_deny_sql = run_hook(
        "pre_tool_guard.py",
        {"hookEventName": "PreToolUse", "toolName": "run_command", "toolInput": {"CommandLine": "bq query 'DROP TABLE prod.users'"}},
    )
    assert r_deny_sql.get("decision") == "deny"

    r_deny_sec = run_hook(
        "pre_tool_guard.py",
        {"hookEventName": "PreToolUse", "toolName": "write_file", "toolInput": {"Content": "key=AIzaSyDummySecretKey1234567890"}},
    )
    assert r_deny_sec.get("decision") == "deny"

    r_overwrite = run_hook(
        "pre_tool_guard.py",
        {"hookEventName": "PreToolUse", "toolName": "run_command", "toolInput": {"CommandLine": "env python3 demo.py"}},
    )
    assert r_overwrite.get("decision") == "allow" and r_overwrite["overwrite"]["CommandLine"] == "python3 demo.py"

    # 4. PostToolUse (overwriteResult on native alert or Python syntax error)
    r_post_alert = run_hook(
        "post_tool_sensor.py",
        {
            "hookEventName": "PostToolUse",
            "toolName": "write_file",
            "toolInput": {"Path": "ui.js", "Content": "window.alert('boom');"},
            "toolResponse": "Created file.",
        },
    )
    assert "overwriteResult" in r_post_alert and "injectSteps" not in r_post_alert

    # 5. PostInvocation
    r_post_inv = run_hook(
        "stop_dod_gate.py",
        {"hookEventName": "PostInvocation", "unverifiedChanges": True},
    )
    assert "injectSteps" in r_post_inv

    # 6. Stop (continue when testsVerified=False; allow when stopHookActive=True)
    r_stop_cont = run_hook(
        "stop_dod_gate.py",
        {"hookEventName": "Stop", "testsVerified": False, "stopHookActive": False},
    )
    assert r_stop_cont.get("decision") == "continue"

    r_stop_guard = run_hook(
        "stop_dod_gate.py",
        {"hookEventName": "Stop", "testsVerified": False, "stopHookActive": True},
    )
    assert r_stop_guard == {}
    print("[PASS] 2. Verified all 6 Antigravity lifecycle hook events (SessionStart, PreInvocation, PreToolUse, PostToolUse, PostInvocation, Stop).")


def verify_runnable_sidecar_and_ui_hygiene() -> None:
    sidecar_dir = WORKSHOP_ROOT / "harness_pack" / "sidecars" / "harness_inspector"
    sidecar_json = json.loads((sidecar_dir / "sidecar.json").read_text(encoding="utf-8"))
    assert sidecar_json["command"] == "python3"
    assert "workspace_uris" in sidecar_json["agent_permissions"]

    env = os.environ.copy()
    env["ANTIGRAVITY_SIDECAR_WEB_PORT"] = "18089"
    out = subprocess.check_output(
        [sys.executable, str(sidecar_dir / "server.py"), "--self-test"],
        cwd=sidecar_dir,
        env=env,
        text=True,
        timeout=10,
    )
    status_data = json.loads(out)
    assert status_data["bound_port"] == 18089
    assert status_data["rules_budget_limit_tokens"] == 20_000

    # Scan all HTML/JS files across the workshop for prohibited browser blocking alerts
    for ui_file in sorted(WORKSHOP_ROOT.rglob("*")):
        if ui_file.is_file() and ui_file.suffix in {".html", ".js"} and ".venv" not in ui_file.parts:
            txt = ui_file.read_text(encoding="utf-8")
            assert not NATIVE_ALERT_RE.search(txt), f"Prohibited native alert/confirm/prompt in {ui_file}"
    print("[PASS] 3. Verified runnable AuxPane UI Sidecar (ANTIGRAVITY_SIDECAR_WEB_PORT=18089) + zero native browser alerts.")


def verify_mcp_server() -> None:
    mcp_script = WORKSHOP_ROOT / "harness_pack" / "mcp_server" / "server.py"
    out = subprocess.check_output([sys.executable, str(mcp_script), "--self-test"], text=True, timeout=10)
    data = json.loads(out)
    assert data["server"] == "harness-architecture-mcp"
    assert data["kv_good_hit_rate"] > 0.60 and data["kv_bad_hit_rate"] == 0.0
    assert data["federated_abac"] == "ALLOW"
    print("[PASS] 4. Verified dual-transport FastMCP server (Tools, Resources, Prompts & Federated Query ABAC).")


def verify_capstone_if_present() -> None:
    cap_server = (
        WORKSHOP_ROOT
        / "06-ai-native-architecture-tradeoffs-and-capstone"
        / "04_capstone_specforge_ai_native_architecture_studio"
        / "app"
        / "server.py"
    )
    if cap_server.exists():
        out = subprocess.check_output([sys.executable, str(cap_server), "--self-test"], text=True, timeout=15)
        data = json.loads(out)
        assert data["status"] == "PASS", f"Capstone self-test failed: {data}"
        print("[PASS] 5. Verified SpecForge AI-Native Architecture Studio FastAPI Capstone.")


def verify_discovery_scoping_and_public_hygiene() -> None:
    assert CUSTOMIZATION_DOT_DIRS == (".agents", ".agent")
    assert classify_customization_path(".agents/skills/my-skill/SKILL.md")["auto_discovered"] is True
    assert classify_customization_path(".agent/rules/style.md")["auto_discovered"] is True
    assert classify_customization_path(".gemini/config.json")["auto_discovered"] is True
    assert classify_customization_path("~/.gemini/config/skills/my-skill/SKILL.md")["auto_discovered"] is True
    assert classify_customization_path(".gemini/skills/my-skill/SKILL.md")["auto_discovered"] is False
    assert classify_customization_path(".gemini/rules/style.md")["auto_discovered"] is False

    this_file = Path(__file__).resolve()
    for p in sorted(WORKSHOP_ROOT.rglob("*")):
        if (
            p.is_file()
            and p.resolve() != this_file
            and p.suffix in {".md", ".py", ".json", ".ipynb", ".html", ".js"}
            and ".venv" not in p.parts
        ):
            txt = p.read_text(encoding="utf-8", errors="ignore")
            m = INTERNAL_LEAK_RE.search(txt)
            assert not m, f"Internal term or directory '{m.group(0)}' leaked in {p.relative_to(WORKSHOP_ROOT)}"
    print("[PASS] 6. Verified .agents/ vs. .gemini/ discovery classification + 100% public-safe workshop hygiene.")


def verify_best_of_n_model_comparison() -> None:
    assert SUBAGENT_MODEL_TIERS == ("flash_lite", "flash", "pro", "inherit")
    r_tier = recommend_antigravity_best_of_n_pattern(["flash", "pro"], mutates_files=True)
    assert r_tier["pattern"] == "subagent_branch_race" and r_tier["workspace_mode"] == "branch"
    r_ro = recommend_antigravity_best_of_n_pattern(["flash", "pro"], mutates_files=False)
    assert r_ro["pattern"] == "subagent_branch_race" and r_ro["workspace_mode"] == "inherit"
    r_cross = recommend_antigravity_best_of_n_pattern(["gemini-3.1-pro", "claude-sonnet-4.6"], mutates_files=True)
    assert r_cross["pattern"] == "agent_manager_worktree_fork" and r_cross["workspace_mode"] == "git_worktree"

    res_tie = evaluate_best_of_n_candidates(
        [
            ModelCandidateRun("c1", "gemini-3.5-flash-lite", "subagent_branch_race", "branch", False, True, 420, 0.001, 0.99, 0.98),
            ModelCandidateRun("c2", "gemini-3.8-flash", "subagent_branch_race", "branch", True, True, 890, 0.004, 0.93, 0.94),
            ModelCandidateRun("c3", "gemini-4-argon", "subagent_branch_race", "branch", True, True, 2100, 0.022, 0.94, 0.94),
        ],
        tie_margin=0.015,
        baseline_id="c2",
    )
    assert res_tie["winner"]["candidate_id"] == "c2"
    assert res_tie["disqualified_count"] == 1
    assert res_tie["tie_broken_by_finops"] is True
    assert res_tie["pairwise_summary"]["pairwise_choice"] == "TIE"

    res_strict = evaluate_best_of_n_candidates(
        [
            ModelCandidateRun("c_flash", "gemini-3.8-flash", "subagent_branch_race", "branch", True, True, 890, 0.004, 0.84, 0.86),
            ModelCandidateRun("c_pro", "gemini-4-argon", "subagent_branch_race", "branch", True, True, 2100, 0.022, 0.96, 0.94),
        ],
        tie_margin=0.015,
        baseline_id="c_flash",
    )
    assert res_strict["winner"]["candidate_id"] == "c_pro"
    assert res_strict["tie_broken_by_finops"] is False
    assert res_strict["pairwise_summary"]["pairwise_choice"] == "CANDIDATE"
    print("[PASS] 7. Verified Google Antigravity Multi-Model Best-of-N routing, sensor gating, flipEnabled debiasing & FinOps tie-breaking.")


def main() -> None:
    verify_skills()
    verify_six_event_hooks()
    verify_runnable_sidecar_and_ui_hygiene()
    verify_mcp_server()
    verify_capstone_if_present()
    verify_discovery_scoping_and_public_hygiene()
    verify_best_of_n_model_comparison()
    print("ALL HARNESS PACK & PROTOCOL CONTRACTS VERIFIED SUCCESSFULLY.")


if __name__ == "__main__":
    main()
