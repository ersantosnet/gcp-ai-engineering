# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""CLI (`agents-cli==1.15.0`) surface, Check 13 banned-flag, eval schema, and `.env.example` lint tests."""

from __future__ import annotations

import json
import re
import subprocess
import warnings
from pathlib import Path

with warnings.catch_warnings():
    warnings.filterwarnings(
        "ignore",
        message=r"Using `@model_validator` with mode='after' on a classmethod is deprecated.*",
        module=r"agentplatform\._genai\.types\..*",
    )
    from google.agents.cli._agent_platform_types import types as ap_types
    from google.agents.cli.eval.cmd_generate import split_case_history
    from google.agents.cli.eval.eval_utils import prepare_eval_metrics

WORKSHOP_DIR = Path(__file__).resolve().parent.parent
AGENTS_CLI_BIN = WORKSHOP_DIR / ".venv" / "bin" / "agents-cli"

OOTB_METRICS = frozenset(
    {
        "FINAL_RESPONSE_MATCH",
        "FINAL_RESPONSE_QUALITY",
        "FINAL_RESPONSE_REFERENCE_FREE",
        "GECKO_TEXT2IMAGE",
        "GECKO_TEXT2VIDEO",
        "GENERAL_QUALITY",
        "GROUNDING",
        "HALLUCINATION",
        "INSTRUCTION_FOLLOWING",
        "MULTI_TURN_GENERAL_QUALITY",
        "MULTI_TURN_TASK_SUCCESS",
        "MULTI_TURN_TEXT_QUALITY",
        "MULTI_TURN_TOOL_USE_QUALITY",
        "MULTI_TURN_TRAJECTORY_QUALITY",
        "SAFETY",
        "TEXT_QUALITY",
        "TOOL_USE_QUALITY",
    }
)

# Constructed dynamically so this test file itself never embeds banned literal strings.
BANNED_TEXT_PATTERNS = (
    re.compile(re.escape("--" + "trace_to_cloud")),
    re.compile(re.escape("--" + "trace-to-cloud")),
    re.compile(re.escape("--" + "registration-mode")),
    re.compile(r"--" + r"agent-card(?!-url)\b"),
    re.compile(r"agents-cli\s+deploy\s+(?:" + "agent-runtime|cloudrun|cloud-run" + r")\b"),
    re.compile(re.escape("anthropics/" + "anthropic-tools")),
)
BANNED_SQL_TABLE_RE = re.compile(r"\b" + "agent_" + r"runs\b", re.IGNORECASE)
BANNED_METRIC_NAMES = frozenset({"trajectory_" + "match", "semantic_" + "similarity"})


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    cli = str(AGENTS_CLI_BIN.absolute()) if AGENTS_CLI_BIN.is_file() else "agents-cli"
    return subprocess.run(
        [cli, *args],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )


def test_agents_cli_v115_version_and_publish_surface() -> None:
    """Verify installed `agents-cli==1.15.x` CLI surface matches workshop commands."""
    ver = _run_cli("--version")
    assert ver.returncode == 0, f"agents-cli --version failed: {ver.stderr}"
    assert "1.15." in (ver.stdout + ver.stderr), f"Expected agents-cli 1.15.x, got: {ver.stdout} {ver.stderr}"

    pub_gemini = _run_cli("publish", "gemini", "--help")
    assert pub_gemini.returncode == 0, pub_gemini.stderr
    for flag in ("--gemini-app-id", "--registration-type", "--agent-card-url"):
        assert flag in pub_gemini.stdout, f"Missing {flag} in `agents-cli publish gemini --help`"

    # Hidden legacy backwards-compatible alias must still parse cleanly.
    pub_ge = _run_cli("publish", "gemini-enterprise", "--help")
    assert pub_ge.returncode == 0, pub_ge.stderr

    deploy_help = _run_cli("deploy", "--help")
    assert deploy_help.returncode == 0, deploy_help.stderr
    for flag in (
        "--deployment-target",
        "--agent-gateway-egress",
        "--agent-identity",
        "--no-wait",
        "--update-env-vars",
    ):
        assert flag in deploy_help.stdout, f"Missing {flag} in `agents-cli deploy --help`"

    eval_run_help = _run_cli("eval", "run", "--help")
    assert eval_run_help.returncode == 0, eval_run_help.stderr
    for flag in ("--qps", "--fail-under"):
        assert flag in eval_run_help.stdout, f"Missing {flag} in `agents-cli eval run --help`"


def test_no_banned_check13_cli_flags_across_workshop() -> None:
    """Ensure zero deprecated or hallucinated CLI flags appear across modules, hubs, console, infra, or reference_app."""
    scan_roots = [
        WORKSHOP_DIR / "reference_app",
        WORKSHOP_DIR / "console",
        WORKSHOP_DIR / "infra",
        WORKSHOP_DIR / "lectures",
        WORKSHOP_DIR / "cheatsheets",
        WORKSHOP_DIR / "architectures",
        WORKSHOP_DIR / "slides",
        *sorted(p for p in WORKSHOP_DIR.glob("m0*_*") if p.is_dir()),
    ]
    violations: list[str] = []
    for root in scan_roots:
        if not root.exists():
            continue
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            if path.suffix not in {".py", ".md", ".sql", ".yaml", ".yml", ".json", ".sh"}:
                continue
            if "__pycache__" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            rel = path.relative_to(WORKSHOP_DIR)
            for pat in BANNED_TEXT_PATTERNS:
                if pat.search(text):
                    violations.append(f"{rel}: matched banned CLI pattern {pat.pattern}")
            if path.suffix == ".sql" and BANNED_SQL_TABLE_RE.search(text):
                violations.append(f"{rel}: referenced legacy table name in SQL")

    assert not violations, "Banned CLI/SQL tokens detected:\n" + "\n".join(violations)


def test_eval_configs_and_datasets_use_valid_17_ootb_metrics() -> None:
    """Validate CLI 17-metric parity, `EvalCase` + `split_case_history`, `prepare_eval_metrics`, and GEPA split."""
    metric_list_res = _run_cli("eval", "metric", "list")
    assert metric_list_res.returncode == 0, metric_list_res.stderr
    cli_metrics = {
        m.group(1)
        for line in metric_list_res.stdout.splitlines()
        if (m := re.match(r"^\s*│\s*([A-Z][A-Z0-9_]+)\s*│\s*$", line))
    }
    assert len(OOTB_METRICS) == 17
    assert cli_metrics == OOTB_METRICS

    eval_dir = WORKSHOP_DIR / "reference_app" / "tests" / "eval"
    dataset_files = sorted((eval_dir / "datasets").glob("*.json"))
    assert len(dataset_files) >= 3
    for ds_path in dataset_files:
        ds_payload = json.loads(ds_path.read_text(encoding="utf-8"))
        cases = ds_payload.get("eval_cases")
        assert isinstance(cases, list) and len(cases) >= 1, f"{ds_path} has empty eval_cases"
        for case in cases:
            vc = ap_types.EvalCase.model_validate(case)
            split_case_history(vc)

    for cfg_name in ("eval_config.yaml", "eval_config.json", "eval_multiturn_config.yaml"):
        prepare_eval_metrics(str(eval_dir / cfg_name), None)

    opt = json.loads((eval_dir / "optimization_config.json").read_text(encoding="utf-8"))
    tr = json.loads((WORKSHOP_DIR / "reference_app" / opt["train_dataset"]).read_text(encoding="utf-8"))
    va = json.loads((WORKSHOP_DIR / "reference_app" / opt["validation_dataset"]).read_text(encoding="utf-8"))
    train_ids = {c["eval_case_id"] for c in tr["eval_cases"]}
    val_ids = {c["eval_case_id"] for c in va["eval_cases"]}
    assert len(train_ids) == 4 and len(val_ids) == 3
    assert train_ids.isdisjoint(val_ids)

    eval_files = sorted(eval_dir.rglob("*eval*.json"))
    for m02_dir in sorted(WORKSHOP_DIR.glob("m02_*")):
        eval_files.extend(sorted(m02_dir.rglob("*eval*.json")))

    assert eval_files, "Expected at least one *eval*.json file under reference_app/tests/eval/"
    for path in eval_files:
        payload = json.loads(path.read_text(encoding="utf-8"))
        assert isinstance(payload, dict), f"{path} must contain a JSON object"
        if "eval_cases" in payload:
            cases = payload["eval_cases"]
            assert isinstance(cases, list) and len(cases) >= 1, f"{path} has empty eval_cases"
            for idx, case in enumerate(cases):
                assert isinstance(case, dict), f"{path} eval_cases[{idx}] must be an object"
                assert "prompt" in case or "agent_data" in case, (
                    f"{path} eval_cases[{idx}] missing prompt or agent_data"
                )
        if "metrics_to_run" in payload:
            metrics = payload["metrics_to_run"]
            assert isinstance(metrics, list) and len(metrics) >= 1, f"{path} has empty metrics_to_run"
            custom_names = {
                str(cm.get("name", "")).strip()
                for cm in payload.get("custom_metrics", [])
                if isinstance(cm, dict)
            }
            for metric in metrics:
                assert metric not in BANNED_METRIC_NAMES, f"{path} uses banned metric {metric}"
                assert metric in OOTB_METRICS or metric in custom_names, (
                    f"{path} uses unknown metric {metric!r} (neither OOTB nor in custom_metrics)"
                )


def test_env_example_has_safe_global_and_regional_defaults() -> None:
    """Verify `.env.example` enforces safe `global` model routing, `us-central1` region, and privacy defaults."""
    env_text = (WORKSHOP_DIR / ".env.example").read_text(encoding="utf-8")
    required_entries = (
        "GOOGLE_CLOUD_LOCATION=global",
        "GOOGLE_CLOUD_REGION=us-central1",
        "GEMINI_MODEL_LOCATION=global",
        "ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false",
        "GEMINI_APP_ID=",
    )
    for item in required_entries:
        assert item in env_text, f"Missing {item!r} in workshops/google-adk-agentcli/.env.example"
    assert "gemini-2.5" not in env_text and "gemini-2.0" not in env_text
