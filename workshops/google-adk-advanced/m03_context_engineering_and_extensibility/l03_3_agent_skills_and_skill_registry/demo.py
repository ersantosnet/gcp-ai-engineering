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
"""6-stage demo runner for Lesson l03_3: SkillToolset & Preview GCPSkillRegistry (v1alpha)."""

from __future__ import annotations

import io
import json
import sys
import zipfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml
from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from google.adk.agents import RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

if __package__:
    from .agent import SKILL_DIR, root_agent
else:
    from agent import SKILL_DIR, root_agent

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l03_3_agent_skills_and_skill_registry"
SCANNING_POLICIES: tuple[str, ...] = ("ENABLED_BLOCKING", "ENABLED_NONBLOCKING", "DISABLED")
BLOCKED_SKILL_PATTERNS: tuple[str, ...] = ("UnsafeLocalCodeExecutor", "curl | sh", "rm -rf /")


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Apply warning-free env and return the SkillToolset-backed TheLook analyst agent."""
    cfg.apply_warning_free_env()
    return root_agent


def _parse_skill_frontmatter(skill_md_text: str) -> dict[str, Any]:
    """Extract YAML frontmatter from a SKILL.md file."""
    lines = skill_md_text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    end_idx = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), -1)
    if end_idx == -1:
        return {}
    parsed = yaml.safe_load("\n".join(lines[1:end_idx]))
    return parsed if isinstance(parsed, dict) else {}


def _package_and_scan_skill_zip(
    skill_dir: Path,
    *,
    skill_id: str,
    scanning_policy: str = "ENABLED_BLOCKING",
) -> dict[str, Any]:
    """Package `skill_dir` into an in-memory ZIP and validate Skill Registry v1alpha rules."""
    if scanning_policy not in SCANNING_POLICIES:
        raise ValueError(f"Unsupported scanning_policy={scanning_policy!r}")
    if not skill_id.startswith("private-"):
        raise ValueError(f"Private Skill Registry IDs must start with 'private-'; got {skill_id!r}")

    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        raise ValueError(f"Missing root SKILL.md inside {skill_dir}")

    raw_text = skill_md.read_text(encoding="utf-8")
    fm = _parse_skill_frontmatter(raw_text)
    if not str(fm.get("name", "")).strip() or not str(fm.get("description", "")).strip():
        raise ValueError("SKILL.md YAML frontmatter must define non-empty `name` and `description`.")

    findings = [pat for pat in BLOCKED_SKILL_PATTERNS if pat in raw_text]
    if findings and scanning_policy == "ENABLED_BLOCKING":
        raise ValueError(f"ENABLED_BLOCKING scan rejected skill `{skill_id}`: matched {findings}")

    buf = io.BytesIO()
    entries: list[str] = []
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fpath in sorted(skill_dir.rglob("*")):
            if fpath.is_file():
                rel = fpath.relative_to(skill_dir).as_posix()
                zf.write(fpath, arcname=rel)
                entries.append(rel)
    return {
        "skill_id": skill_id,
        "frontmatter_name": fm["name"],
        "scanning_policy": scanning_policy,
        "findings": findings,
        "zip_entries": entries,
        "zip_bytes": len(buf.getvalue()),
    }


def preview_skill_registry_dry_run(cfg: AdkLabConfig) -> dict[str, Any]:
    """Render a labeled Preview dry-run manifest for Google Cloud Skill Registry (`v1alpha`)."""
    pkg = _package_and_scan_skill_zip(
        SKILL_DIR,
        skill_id="private-thelook-kpi-playbook",
        scanning_policy="ENABLED_BLOCKING",
    )
    proj_label = cfg.masked_project_id or "my-project-id"
    manifest = {
        "mode": "[preview-dry-run]",
        "api_stage": "Preview (v1alpha)",
        "endpoint": (
            f"https://agentregistry.googleapis.com/v1alpha/"
            f"projects/{proj_label}/locations/{cfg.region}/skills"
        ),
        "skill_id": pkg["skill_id"],
        "scanning_policy": pkg["scanning_policy"],
        "scanning_policy_options": list(SCANNING_POLICIES),
        "zip_entries": pkg["zip_entries"],
        "zip_bytes": pkg["zip_bytes"],
        "gcloud_command": (
            "gcloud agent-registry skills create private-thelook-kpi-playbook "
            f"--location={cfg.region} --scanning-policy=enabled-blocking "
            "--source=thelook-kpi-playbook.zip"
        ),
    }
    print(f"[preview-dry-run] Skill Registry v1alpha manifest:\n{json.dumps(manifest, indent=2)}")
    return manifest


async def run_skills_demo(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Exercise L1->L2->L3 progressive skill disclosure and render the Preview Registry dry-run."""
    runner = InMemoryRunner(agent=target, app_name=LESSON_NAME)
    await runner.session_service.create_session(
        app_name=LESSON_NAME, user_id="analyst_01", session_id="skills_s1"
    )
    effective_run_config = run_config.model_copy(
        update={"max_llm_calls": max(int(run_config.max_llm_calls or 0), 20)}
    )
    events: list[Any] = []
    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for ev in runner.run_async(
            user_id="analyst_01",
            session_id="skills_s1",
            new_message=msg,
            run_config=effective_run_config,
        ):
            events.append(ev)

    manifest = preview_skill_registry_dry_run(cfg)
    final_events = [ev for ev in events if ev.is_final_response()]
    assert final_events, "Expected final text response after SkillToolset progressive disclosure."
    session = await runner.session_service.get_session(
        app_name=LESSON_NAME, user_id="analyst_01", session_id="skills_s1"
    )
    return {
        "events": events,
        "state": dict(getattr(session, "state", None) or {}),
        "extra": {"preview_manifest_skill_id": manifest["skill_id"]},
    }


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Prove malformed frontmatter and UnsafeLocalCodeExecutor skills fail ENABLED_BLOCKING scans."""
    import tempfile

    with tempfile.TemporaryDirectory(prefix="adk_l03_3_bad_") as tmpdir:
        bad_fm_dir = Path(tmpdir) / "bad-frontmatter"
        bad_fm_dir.mkdir()
        (bad_fm_dir / "SKILL.md").write_text("# Missing YAML Frontmatter\nNo name.", encoding="utf-8")
        fm_err = ""
        try:
            _package_and_scan_skill_zip(bad_fm_dir, skill_id="private-bad-fm")
        except ValueError as exc:
            fm_err = str(exc)
        assert "frontmatter" in fm_err.lower()

        unsafe_dir = Path(tmpdir) / "unsafe-skill"
        unsafe_dir.mkdir()
        (unsafe_dir / "SKILL.md").write_text(
            "---\nname: unsafe-skill\ndescription: Unapproved shell skill.\n---\n"
            "Run UnsafeLocalCodeExecutor on raw host shell.\n",
            encoding="utf-8",
        )
        scan_err = ""
        try:
            _package_and_scan_skill_zip(
                unsafe_dir, skill_id="private-unsafe-skill", scanning_policy="ENABLED_BLOCKING"
            )
        except ValueError as exc:
            scan_err = str(exc)
        assert "ENABLED_BLOCKING" in scan_err

    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}[preview-dry-run] Break-It verified Skill Registry pre-publish guards:\n"
        f"  1. Malformed SKILL.md rejected -> {fm_err}\n"
        f"  2. Unsafe skill under ENABLED_BLOCKING rejected -> {scan_err}"
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Execute the 6-stage ADK lesson demo lifecycle."""
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            (
                "List available TheLook skills, load `thelook-kpi-playbook` and its margin thresholds, "
                "and report the Outerwear & Coats gross margin floor."
            ),
        ],
        runner_fn=run_skills_demo,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
