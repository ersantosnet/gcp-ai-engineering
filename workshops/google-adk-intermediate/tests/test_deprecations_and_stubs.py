# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Deprecation exclusivity, 15 legacy stub hygiene, infra dry-run, and live-mode guard tests."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from conftest import APPENDIX_LESSONS, LEGACY_STUB_DIRS, WORKSHOP_DIR, run_script

EXPECTED_APPENDIX_CLASSES: dict[str, str] = {
    "l90_1_sequential_agent": "SequentialAgent",
    "l90_2_parallel_agent": "ParallelAgent",
    "l90_3_loop_agent": "LoopAgent",
}
MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)\s]+)\)")


@pytest.mark.parametrize(("mod_name", "lesson_name"), APPENDIX_LESSONS)
def test_m90_appendix_lessons_emit_caller_line_workflow_deprecations(
    mod_name: str, lesson_name: str, run_cached_script
) -> None:
    """Only the three m90_ lessons emit caller-line Sequential/Parallel/LoopAgent DeprecationWarnings."""
    res = run_cached_script(
        f"{mod_name}/{lesson_name}/demo.py",
        ["--offline"],
        warning_action="default::DeprecationWarning",
    )
    assert res.returncode == 0, res.stderr
    expected_cls = EXPECTED_APPENDIX_CLASSES[lesson_name]
    assert "DeprecationWarning" in res.stderr
    assert expected_cls in res.stderr
    assert f"{lesson_name}/agent.py" in res.stderr


@pytest.mark.parametrize("stub_name", LEGACY_STUB_DIRS)
def test_all_15_legacy_stubs_contain_only_valid_readme(stub_name: str) -> None:
    """Each of the 15 legacy folders must hold strictly ['README.md'] with a resolving link."""
    stub_dir = WORKSHOP_DIR / stub_name
    assert stub_dir.is_dir(), f"Missing moved-to stub directory: {stub_dir}"
    files = sorted(
        p.relative_to(stub_dir).as_posix()
        for p in stub_dir.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and ".adk" not in p.parts
    )
    assert files == ["README.md"], f"{stub_name} has stray files: {files}"

    readme_text = (stub_dir / "README.md").read_text(encoding="utf-8")
    rel_links = [
        target
        for target in MD_LINK_RE.findall(readme_text)
        if not target.startswith(("http://", "https://", "#"))
    ]
    assert rel_links, f"{stub_name}/README.md must link to its new lesson location"
    assert any((stub_dir / target.split("#", 1)[0]).resolve().exists() for target in rel_links), (
        f"{stub_name}/README.md has no resolving relative link: {rel_links}"
    )


def test_infra_bootstrap_teardown_and_seed_thelook_dry_runs(tmp_path: Path) -> None:
    """All infra dry-run CLIs must exit 0 with zero cloud calls and 0 active ledger entries."""
    ledger = tmp_path / "empty_ledger.json"

    boot = run_script("infra/bootstrap.py", ["--dry-run"], ledger_path=ledger)
    assert boot.returncode == 0, boot.stderr
    assert "google-adk-intermediate" in boot.stdout

    seed = run_script("infra/seed_thelook.py", ["--dry-run"], ledger_path=ledger)
    assert seed.returncode == 0, seed.stderr
    assert "thelook_orders_copy" in seed.stdout
    assert "thelook_users_copy" in seed.stdout
    assert "bq_table" in seed.stdout

    td = run_script("infra/teardown.py", ["--dry-run", "--ledger", str(ledger)], ledger_path=ledger)
    assert td.returncode == 0, td.stderr
    json_start = td.stdout.find("{")
    assert json_start != -1, td.stdout
    parsed = json.loads(td.stdout[json_start:])
    assert parsed.get("active_entries", parsed.get("remaining_active", -1)) == 0


def test_live_mode_without_project_exits_with_code_2(tmp_path: Path) -> None:
    """Running demo.py without --offline and without a valid GCP project must exit 2."""
    res = run_script(
        "m04_callbacks_and_guardrails/l04_1_agent_lifecycle_callbacks/demo.py",
        [],
        env_overrides={
            "ADK_OFFLINE": None,
            "GOOGLE_CLOUD_PROJECT": "my-project-id",
            "PROJECT_ID": None,
            "GCP_PROJECT_ID": None,
            "CLOUDSDK_CORE_PROJECT": None,
            "DOTENV_PATH": str(tmp_path / "missing.env"),
        },
        ledger_path=tmp_path / "ledger.json",
    )
    assert res.returncode == 2, f"Expected exit code 2, got {res.returncode}\n{res.stderr}"
