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
"""Contract tests for `reference_app/` `NestedAgentLoader`, thin-lesson layout, `infra/`, stubs, and `live_smoke.txt`."""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

import yaml
from google.adk.agents import BaseAgent
from google.adk.apps import App
from google.adk.cli.utils._nested_agent_loader import NestedAgentLoader

WORKSHOP_DIR = Path(__file__).resolve().parent.parent
VENV_PYTHON = WORKSHOP_DIR / ".venv" / "bin" / "python"
RESERVED_HEALTH_PATH = "/" + "healthz"
OWNED_LEGACY_STUBS = (
    "module_05_deploy_agent_runtime",
    "module_05_deploy_cloud_run",
    "module_06_publish_enterprise",
    "module_07_observability_telemetry",
)


def test_reference_app_loads_via_nested_agent_loader(monkeypatch) -> None:
    """Confirm `reference_app/` declares its agent package and loads cleanly via `NestedAgentLoader`."""
    monkeypatch.setenv("ADK_OFFLINE", "1")
    ref_dir = WORKSHOP_DIR / "reference_app"
    manifest_path = ref_dir / "agents-cli-manifest.yaml"
    assert manifest_path.is_file(), "reference_app/agents-cli-manifest.yaml is missing"

    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    assert isinstance(manifest, dict)
    agent_dir = str(manifest.get("agent_directory", "")).strip()
    assert agent_dir, "agents-cli-manifest.yaml must declare agent_directory"

    loader = NestedAgentLoader(str(ref_dir))
    discovered = list(loader.list_agents())
    assert agent_dir in discovered, f"Expected {agent_dir!r} in NestedAgentLoader agents {discovered}"

    loaded = loader.load_agent(agent_dir)
    assert isinstance(loaded, (App, BaseAgent))


def test_thin_lesson_architecture_zero_per_lesson_agents() -> None:
    """Verify agentcli thin-lesson contract: ZERO `agent.py` or `__init__.py` inside `m01_*`–`m05_*`."""
    forbidden: list[str] = []
    for mod_dir in sorted(WORKSHOP_DIR.glob("m0*_*")):
        if not mod_dir.is_dir():
            continue
        for fname in ("agent.py", "__init__.py"):
            for found in mod_dir.rglob(fname):
                if "__pycache__" not in found.parts:
                    forbidden.append(str(found.relative_to(WORKSHOP_DIR)))
    assert not forbidden, f"Forbidden per-lesson agent/init files found: {forbidden}"


def test_preview_gke_manifests_and_terraform_safe_defaults() -> None:
    """Verify Preview GKE YAML manifests, Terraform billing override, and `bootstrap.py` regional preference."""
    manifests_dir = WORKSHOP_DIR / "infra" / "manifests"
    deployment_yaml = manifests_dir / "gke_deployment_workload_identity.yaml"
    gateway_yaml = manifests_dir / "gke_agent_gateway.yaml"
    assert deployment_yaml.is_file()
    assert gateway_yaml.is_file()

    for manifest_file in (deployment_yaml, gateway_yaml):
        raw = manifest_file.read_text(encoding="utf-8")
        assert RESERVED_HEALTH_PATH not in raw, f"Reserved health path found in {manifest_file.name}"
        docs = [d for d in yaml.safe_load_all(raw) if d is not None]
        assert len(docs) >= 2, f"Expected >= 2 Kubernetes documents in {manifest_file.name}"

    dep_raw = deployment_yaml.read_text(encoding="utf-8")
    assert 'path: /health' in dep_raw
    assert 'ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS' in dep_raw

    main_tf = (WORKSHOP_DIR / "infra" / "main.tf").read_text(encoding="utf-8")
    assert main_tf.count("user_project_override = true") >= 2
    assert main_tf.count("billing_project       = var.project_id") >= 2

    vars_tf = (WORKSHOP_DIR / "infra" / "variables.tf").read_text(encoding="utf-8")
    gke_block = re.search(
        r'variable\s+"enable_gke_autopilot"\s*\{[^}]*default\s*=\s*(true|false)',
        vars_tf,
        re.DOTALL,
    )
    assert gke_block is not None and gke_block.group(1) == "false"

    # Verify bootstrap.py prefers regional us-central1 even when GOOGLE_CLOUD_LOCATION=global.
    env = {
        **os.environ,
        "PYTHONDONTWRITEBYTECODE": "1",
        "GOOGLE_CLOUD_LOCATION": "global",
    }
    env.pop("GOOGLE_CLOUD_REGION", None)
    env.pop("ADK_LAB_REGION", None)
    py = str(VENV_PYTHON.absolute())
    proc = subprocess.run(
        [py, "-B", str(WORKSHOP_DIR / "infra" / "bootstrap.py"), "--dry-run"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    json_start = proc.stdout.index("{")
    parsed = json.loads(proc.stdout[json_start:])
    assert parsed["region"] == "us-central1", f"Expected us-central1 regional preference, got {parsed}"


def test_legacy_module_stubs_clean_and_valid() -> None:
    """Confirm legacy `modules/module_05..07` folders contain ONLY `README.md` with valid relative links."""
    link_re = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
    for folder_name in OWNED_LEGACY_STUBS:
        stub_dir = WORKSHOP_DIR / "modules" / folder_name
        assert stub_dir.is_dir(), f"Missing stub directory {stub_dir}"
        entries = sorted(p.name for p in stub_dir.iterdir())
        assert entries == ["README.md"], f"{folder_name} must contain only README.md, found {entries}"
        text = (stub_dir / "README.md").read_text(encoding="utf-8")
        links = [
            target
            for target in link_re.findall(text)
            if not target.startswith(("http://", "https://", "#"))
        ]
        assert links, f"{folder_name}/README.md must link to its new module location"
        for target in links:
            resolved = (stub_dir / target.split("#", 1)[0]).resolve()
            assert resolved.exists(), f"{folder_name}/README.md has broken relative link: {target}"


def test_live_smoke_manifest_targets_exist_and_exclude_unsafe() -> None:
    """Confirm `tests/live_smoke.txt` targets exist on disk and strictly exclude GKE (`l04_3`) and publish (`l05_1`)."""
    smoke_path = WORKSHOP_DIR / "tests" / "live_smoke.txt"
    assert smoke_path.is_file()
    entries = [
        line.strip()
        for line in smoke_path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    assert len(entries) >= 6
    for rel in entries:
        assert rel.endswith("/demo.py"), f"Unexpected smoke target: {rel}"
        assert "l04_3" not in rel, "Preview GKE lesson l04_3 must be excluded from live_smoke.txt"
        assert "l05_1" not in rel, "Gemini Enterprise publish lesson l05_1 must be excluded from live_smoke.txt"
        assert (WORKSHOP_DIR / rel).is_file(), f"Missing live_smoke target on disk: {rel}"
