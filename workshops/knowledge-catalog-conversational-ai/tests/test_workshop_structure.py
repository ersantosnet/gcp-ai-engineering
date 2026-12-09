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
"""Structural sanity tests for workshop hubs, skills, fixtures, and module layout."""

from __future__ import annotations

import ast
import importlib
import importlib.metadata as im
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import pytest

WORKSHOP_ROOT = Path(__file__).resolve().parent.parent

_PRUNED_DIRS: frozenset[str] = frozenset(
    {
        ".venv",
        "__pycache__",
        ".git",
        ".pytest_cache",
        ".ruff_cache",
        ".terraform",
        ".adk",
        ".ipynb_checkpoints",
        ".cache",
        "node_modules",
    }
)

_CELLS2_ENV_KEYS: tuple[str, ...] = (
    "GCP_AI_ENG_REPO_ROOT",
    "GOOGLE_CLOUD_PROJECT",
    "GCP_PROJECT_ID",
    "GCLOUD_PROJECT",
    "CLOUDSDK_CORE_PROJECT",
    "KC_AI_REFRESH_CHECKOUT",
    "GOOGLE_GENAI_USE_ENTERPRISE",
    "GOOGLE_GENAI_USE_VERTEXAI",
    "ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS",
    "OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT",
    "VERTEX_PRODUCT",
    "COLAB_ENTERPRISE",
    "BIGQUERY_STUDIO",
    "DL_ANACONDA_HOME",
    "COLAB_RELEASE_TAG",
    "COLAB_GPU",
)

EXPECTED_MODULES: tuple[str, ...] = (
    "01_catalog_foundations_and_ai_context_model",
    "02_business_glossaries_relationships_and_context_sets",
    "03_data_quality_profiling_insights_and_lineage",
    "04_data_domains_products_and_event_governance",
    "05_managed_connectivity_and_cross_cloud_federation",
    "06_conversational_analytics_and_bigquery_data_agents",
    "07_gemini_enterprise_federated_search_and_a2a",
    "08_adk_agents_hosted_mcp_and_safety_gates",
    "09_eval_finops_context_testing_and_capstone",
)


def test_core_files_and_skills_present() -> None:
    for rel in (
        "README.md",
        "INSTRUCTOR_GUIDE.md",
        "pyproject.toml",
        ".env.example",
        ".gitignore",
        "00_setup_and_knowledge_catalog_compass.ipynb",
        "skills/knowledge-catalog-governance/SKILL.md",
        "skills/data-context-verifier/SKILL.md",
        "references/README.md",
        "data/kc_ai_docs_urls.json",
        "data/seed_kc_mesh.sql",
        "data/eval_golden_20.jsonl",
    ):
        assert (WORKSHOP_ROOT / rel).is_file(), f"Missing required file: {rel}"
    assert not (WORKSHOP_ROOT / "kc_ai_lab" / "offline.py").exists()


def test_modules_and_hub_directories_present() -> None:
    for mod in EXPECTED_MODULES:
        assert (WORKSHOP_ROOT / mod / "README.md").is_file(), f"Missing {mod}/README.md"
    for hub in ("lectures", "architectures", "cheatsheets", "slides", "references"):
        assert (WORKSHOP_ROOT / hub / "README.md").is_file(), f"Missing {hub}/README.md"
    manifest = json.loads((WORKSHOP_ROOT / "data" / "kc_ai_docs_urls.json").read_text(encoding="utf-8"))
    assert manifest["http_verified"] is True and len(manifest["urls"]) == 471


def _extract_hcl_block(hcl_text: str, header_pattern: str) -> str:
    match = re.search(header_pattern, hcl_text)
    assert match is not None, f"Missing HCL block matching {header_pattern!r}"
    depth = 1
    idx = match.end()
    while idx < len(hcl_text) and depth > 0:
        ch = hcl_text[idx]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        idx += 1
    assert depth == 0, f"Unclosed HCL block matching {header_pattern!r}"
    return hcl_text[match.end() : idx - 1]


def test_terraform_notebook_apis_and_network_invariants() -> None:
    """Verify BigQuery Studio APIs, default PGA VPC, opt-in Cloud NAT, validations, and guarded outputs."""
    infra_dir = WORKSHOP_ROOT / "infra"
    main_tf = (infra_dir / "main.tf").read_text(encoding="utf-8")
    vars_tf = (infra_dir / "variables.tf").read_text(encoding="utf-8")
    outputs_tf = (infra_dir / "outputs.tf").read_text(encoding="utf-8")

    # 1. Core APIs include notebook services and compute.googleapis.com is not duplicated in optional_apis
    core_apis_match = re.search(r"core_workshop_apis\s*=\s*toset\(\[(.*?)\]\)", main_tf, re.DOTALL)
    assert core_apis_match is not None, "Missing local.core_workshop_apis in infra/main.tf"
    core_apis_block = core_apis_match.group(1)
    for api in (
        "compute.googleapis.com",
        "dataform.googleapis.com",
        "bigqueryunified.googleapis.com",
    ):
        assert f'"{api}"' in core_apis_block, f"{api} missing from local.core_workshop_apis"

    optional_apis_match = re.search(r"optional_apis\s*=\s*setunion\((.*?)\n\s*\)", main_tf, re.DOTALL)
    assert optional_apis_match is not None, "Missing local.optional_apis in infra/main.tf"
    assert "compute.googleapis.com" not in optional_apis_match.group(1), (
        "compute.googleapis.com must not be duplicated in local.optional_apis"
    )
    assert re.search(
        r"provision_notebook_network\s*=\s*var\.create_notebook_network\s*\|\|\s*var\.enable_network_pga",
        main_tf,
    )

    # 2. Variable defaults and validation blocks
    create_net_block = _extract_hcl_block(vars_tf, r'\bvariable\s+"create_notebook_network"\s*\{')
    assert re.search(r"\bdefault\s*=\s*true\b", create_net_block) is not None

    for opt_false_var in ("enable_network_pga", "enable_vpc_flow_logs"):
        block = _extract_hcl_block(vars_tf, rf'\bvariable\s+"{opt_false_var}"\s*\{{')
        assert re.search(r"\bdefault\s*=\s*false\b", block) is not None

    project_id_block = _extract_hcl_block(vars_tf, r'\bvariable\s+"project_id"\s*\{')
    assert "validation" in project_id_block
    assert "your-gcp-project-id" in project_id_block
    assert r"^[a-z][a-z0-9-]{4,28}[a-z0-9]$" in project_id_block

    subnet_cidr_block = _extract_hcl_block(vars_tf, r'\bvariable\s+"subnet_cidr"\s*\{')
    assert "validation" in subnet_cidr_block
    assert "cidrnetmask(var.subnet_cidr)" in subnet_cidr_block
    assert "192" in subnet_cidr_block and "172" in subnet_cidr_block and "10" in subnet_cidr_block
    assert "2[0-8]" in subnet_cidr_block

    # 3. VPC, subnet (with dynamic log_config), subnet-scoped IAM, Cloud Router, and Cloud NAT
    vpc_block = _extract_hcl_block(main_tf, r'\bresource\s+"google_compute_network"\s+"pga_vpc"\s*\{')
    assert "local.provision_notebook_network ? 1 : 0" in vpc_block
    assert re.search(r"\bauto_create_subnetworks\s*=\s*false\b", vpc_block) is not None

    subnet_block = _extract_hcl_block(
        main_tf, r'\bresource\s+"google_compute_subnetwork"\s+"pga_subnet"\s*\{'
    )
    assert "local.provision_notebook_network ? 1 : 0" in subnet_block
    assert re.search(r"\bprivate_ip_google_access\s*=\s*true\b", subnet_block) is not None
    assert 'dynamic "log_config"' in subnet_block
    assert "var.enable_vpc_flow_logs" in subnet_block

    sub_iam_block = _extract_hcl_block(
        main_tf,
        r'\bresource\s+"google_compute_subnetwork_iam_member"\s+"active_principal_network_user"\s*\{',
    )
    assert 'role       = "roles/compute.networkUser"' in sub_iam_block or (
        re.search(r'\brole\s*=\s*"roles/compute\.networkUser"', sub_iam_block) is not None
    )
    assert "var.active_principal_member" in sub_iam_block
    assert "local.provision_notebook_network" in sub_iam_block

    router_block = _extract_hcl_block(
        main_tf, r'\bresource\s+"google_compute_router"\s+"pga_router"\s*\{'
    )
    assert "var.enable_network_pga ? 1 : 0" in router_block

    nat_block = _extract_hcl_block(
        main_tf, r'\bresource\s+"google_compute_router_nat"\s+"pga_nat"\s*\{'
    )
    assert "var.enable_network_pga ? 1 : 0" in nat_block
    assert re.search(r'\bnat_ip_allocate_option\s*=\s*"AUTO_ONLY"', nat_block) is not None
    assert (
        re.search(
            r'\bsource_subnetwork_ip_ranges_to_nat\s*=\s*"LIST_OF_SUBNETWORKS"', nat_block
        )
        is not None
    )
    assert "google_compute_subnetwork.pga_subnet[0].id" in nat_block
    assert '"ALL_IP_RANGES"' in nat_block
    assert re.search(r"\benable\s*=\s*true\b", nat_block) is not None
    assert re.search(r'\bfilter\s*=\s*"ERRORS_ONLY"', nat_block) is not None

    # 4. Guarded network outputs
    for out_name in (
        "notebook_vpc_name",
        "notebook_subnet_name",
        "notebook_subnet_id",
        "cloud_nat_enabled",
    ):
        out_block = _extract_hcl_block(outputs_tf, rf'\boutput\s+"{out_name}"\s*\{{')
        assert re.search(r"length\([^)]+\)\s*>\s*0", out_block) is not None, (
            f"output {out_name!r} must be guarded with length(...) > 0"
        )


def _iter_workshop_files(suffix: str) -> list[Path]:
    """Walk `WORKSHOP_ROOT` pruning caches/venvs and return sorted paths with `suffix`."""
    matched: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(WORKSHOP_ROOT):
        dirnames[:] = sorted(d for d in dirnames if d not in _PRUNED_DIRS)
        for name in sorted(filenames):
            if name.endswith(suffix):
                matched.append(Path(dirpath) / name)
    return matched


def _load_cell_source(nb_path: Path, cell_idx: int) -> str:
    nb = json.loads(nb_path.read_text(encoding="utf-8"))
    return "".join(nb["cells"][cell_idx].get("source", []))


def _ensure_kc_ai_lab_imported() -> None:
    """Pre-import `kc_ai_lab` modules with `WORKSHOP_ROOT` on `sys.path` for standalone runs."""
    if str(WORKSHOP_ROOT) not in sys.path:
        sys.path.insert(0, str(WORKSHOP_ROOT))
    importlib.import_module("kc_ai_lab.config")
    importlib.import_module("kc_ai_lab.preflight")


def _isolate_cloud_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Isolate env vars read/written by `cells[2]` and avoid live ADC lookup."""
    for key in _CELLS2_ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "demo-proj-12345")


def _check_ast_py310_and_no_utc(source: str, label: str, violations: list[str]) -> None:
    """Verify Python 3.10 AST compatibility and zero `datetime.UTC` usage."""
    try:
        tree = ast.parse(source, filename=label, feature_version=(3, 10))
    except SyntaxError as exc:
        violations.append(f"{label}:{exc.lineno}: Python 3.10 SyntaxError: {exc.msg}")
        return

    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Attribute)
            and node.attr == "UTC"
            and isinstance(node.value, ast.Name)
            and node.value.id == "datetime"
        ):
            violations.append(f"{label}:{node.lineno}: forbidden datetime.UTC attribute access")
        elif isinstance(node, ast.ImportFrom) and node.module == "datetime":
            if any(alias.name == "UTC" for alias in node.names):
                violations.append(f"{label}:{node.lineno}: forbidden `from datetime import UTC`")


def test_python_310_ast_and_zero_datetime_utc() -> None:
    """All workshop `.py` files and `.ipynb` code cells parse in Python 3.10 without `datetime.UTC`."""
    py_files = _iter_workshop_files(".py")
    nb_files = _iter_workshop_files(".ipynb")
    assert len(py_files) > 0, "Expected workshop .py files"
    assert len(nb_files) == 35, f"Expected 35 notebooks, found {len(nb_files)}"

    violations: list[str] = []
    for py_path in py_files:
        rel = py_path.relative_to(WORKSHOP_ROOT).as_posix()
        _check_ast_py310_and_no_utc(py_path.read_text(encoding="utf-8"), rel, violations)

    for nb_path in nb_files:
        rel = nb_path.relative_to(WORKSHOP_ROOT).as_posix()
        nb = json.loads(nb_path.read_text(encoding="utf-8"))
        for idx, cell in enumerate(nb.get("cells", [])):
            if cell.get("cell_type") != "code":
                continue
            raw_src = "".join(cell.get("source", []))
            if raw_src.lstrip().startswith("%%"):
                continue
            cleaned_lines = [
                "" if line.lstrip().startswith(("%", "!")) else line
                for line in raw_src.splitlines()
            ]
            cleaned = "\n".join(cleaned_lines)
            _check_ast_py310_and_no_utc(cleaned, f"{rel}#cell[{idx}]", violations)

    assert not violations, "Python 3.10 / datetime.UTC violations:\n" + "\n".join(violations)


def test_load_config_cloudsdk_core_project_resolution(tmp_path: Path) -> None:
    """Verify `CLOUDSDK_CORE_PROJECT` fallback and 4-level project env precedence."""
    _ensure_kc_ai_lab_imported()
    from kc_ai_lab.config import load_config

    missing_env = tmp_path / ".env"

    cfg_cloudsdk = load_config(
        environ={"CLOUDSDK_CORE_PROJECT": "demo-proj-12345"},
        env_path=missing_env,
    )
    assert cfg_cloudsdk.project_id == "demo-proj-12345"

    cfg_gcloud = load_config(
        environ={
            "GCLOUD_PROJECT": "proj-gcloud-1",
            "CLOUDSDK_CORE_PROJECT": "proj-cloudsdk-2",
        },
        env_path=missing_env,
    )
    assert cfg_gcloud.project_id == "proj-gcloud-1"

    cfg_gcp = load_config(
        environ={
            "GCP_PROJECT_ID": "proj-gcp-1",
            "GCLOUD_PROJECT": "proj-gcloud-2",
            "CLOUDSDK_CORE_PROJECT": "proj-cloudsdk-3",
        },
        env_path=missing_env,
    )
    assert cfg_gcp.project_id == "proj-gcp-1"

    cfg_google = load_config(
        environ={
            "GOOGLE_CLOUD_PROJECT": "proj-google-1",
            "GCP_PROJECT_ID": "proj-gcp-2",
            "GCLOUD_PROJECT": "proj-gcloud-3",
            "CLOUDSDK_CORE_PROJECT": "proj-cloudsdk-4",
        },
        env_path=missing_env,
    )
    assert cfg_google.project_id == "proj-google-1"

    dotenv_file = tmp_path / "dotenv_cloudsdk.env"
    dotenv_file.write_text("CLOUDSDK_CORE_PROJECT=dotenv-proj-123\n", encoding="utf-8")
    assert load_config(environ={}, env_path=dotenv_file).project_id == "dotenv-proj-123"
    assert (
        load_config(
            environ={"CLOUDSDK_CORE_PROJECT": "env-proj-456"},
            env_path=dotenv_file,
        ).project_id
        == "env-proj-456"
    )


def test_all_35_notebooks_cells2_drift_lock_and_setup_cell6(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Enforce single canonical `cells[2]` across all 35 notebooks and `00_setup` `cells[6]` guard."""
    nb_files = _iter_workshop_files(".ipynb")
    assert len(nb_files) == 35, f"Expected 35 notebooks, found {len(nb_files)}"

    rel_lesson_re = re.compile(r'^_REL_LESSON\s*=\s*"([^"]*)"$', re.MULTILINE)
    templates: dict[str, list[str]] = {}

    for nb_path in nb_files:
        rel = nb_path.relative_to(WORKSHOP_ROOT).as_posix()
        nb = json.loads(nb_path.read_text(encoding="utf-8"))
        cells = nb.get("cells", [])
        assert len(cells) > 2, f"{rel} has fewer than 3 cells"
        cell2 = cells[2]
        assert cell2.get("cell_type") == "code", f"{rel} cells[2] must be a code cell"
        tags = cell2.get("metadata", {}).get("tags", [])
        assert "setup" in tags, f"{rel} cells[2] missing 'setup' metadata tag"

        src = "".join(cell2.get("source", []))
        expected_rel = (
            "."
            if nb_path == WORKSHOP_ROOT / "00_setup_and_knowledge_catalog_compass.ipynb"
            else nb_path.parent.relative_to(WORKSHOP_ROOT).as_posix()
        )
        matches = rel_lesson_re.findall(src)
        assert matches == [expected_rel], (
            f"{rel} cells[2] _REL_LESSON mismatch: got {matches!r}, expected {[expected_rel]!r}"
        )
        normalized = rel_lesson_re.sub('_REL_LESSON = "<REL_LESSON>"', src)
        templates.setdefault(normalized, []).append(rel)

    assert len(templates) == 1, (
        f"Expected 1 canonical cells[2] across 35 notebooks, found {len(templates)} variants: "
        + ", ".join(f"{len(paths)}x({paths[0]})" for paths in templates.values())
    )

    setup_nb = WORKSHOP_ROOT / "00_setup_and_knowledge_catalog_compass.ipynb"
    cell6_src = _load_cell_source(setup_nb, 6)

    def _stub_version(pkg: str) -> str:
        if pkg == "toolbox-adk":
            raise im.PackageNotFoundError(pkg)
        return "9.9.9"

    monkeypatch.setattr(im, "version", _stub_version)
    capsys.readouterr()
    exec(compile(cell6_src, str(setup_nb) + "#cell[6]", "exec"), {})
    out = capsys.readouterr().out
    assert "toolbox-adk" in out
    assert "enable_network_pga = true" in out
    assert "google-cloud-dataplex" in out
    assert "9.9.9" in out


def test_cells2_cloud_runtime_git_staging_and_cache(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify staged clone timeout cleanup, sparse-checkout add/refresh, non-git swap, and cache hit."""
    _ensure_kc_ai_lab_imported()
    base_sys_path = list(sys.path)
    monkeypatch.setattr(sys, "path", list(base_sys_path))
    _isolate_cloud_env(monkeypatch)

    setup_nb = WORKSHOP_ROOT / "00_setup_and_knowledge_catalog_compass.ipynb"
    lesson_rel = (
        "02_business_glossaries_relationships_and_context_sets/"
        "02.4_context_sets_okf_v02_and_knowledge_studio"
    )
    lesson_nb = WORKSHOP_ROOT / lesson_rel / "demo.ipynb"
    setup_cell2 = _load_cell_source(setup_nb, 2)
    lesson_cell2 = _load_cell_source(lesson_nb, 2)
    sparse_target = "workshops/knowledge-catalog-conversational-ai"

    def _all_pkgs_satisfied(dist: str) -> str:
        if dist == "google-adk":
            return "2.15.0"
        return "99.0.0"

    monkeypatch.setattr(im, "version", _all_pkgs_satisfied)

    def _reset_case(name: str) -> tuple[Path, Path]:
        case_dir = tmp_path / name
        work_dir = case_dir / "work"
        tmp_root = case_dir / "tmp"
        work_dir.mkdir(parents=True)
        tmp_root.mkdir(parents=True)
        monkeypatch.chdir(work_dir)
        monkeypatch.setattr(tempfile, "gettempdir", lambda r=tmp_root: str(r))
        monkeypatch.setattr(sys, "path", list(base_sys_path))
        monkeypatch.delenv("KC_AI_REFRESH_CHECKOUT", raising=False)
        return work_dir, tmp_root

    # 1. Staged git clone timeout cleans staging dir, preserves sibling workshop, raises actionable error
    _, tmp_root_1 = _reset_case("case_1_clone_timeout")
    sibling_file = tmp_root_1 / "_gcp_ai_eng" / "workshops" / "other-workshop" / "keep.txt"
    sibling_file.parent.mkdir(parents=True)
    sibling_file.write_text("preserve-sibling", encoding="utf-8")

    def _timeout_clone(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        if "clone" in cmd:
            raise subprocess.TimeoutExpired(cmd=cmd, timeout=kwargs.get("timeout", 15))
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(subprocess, "run", _timeout_clone)
    with pytest.raises(RuntimeError) as exc_info:
        exec(compile(setup_cell2, "case_1", "exec"), {})
    err_msg = str(exc_info.value)
    assert "enable_network_pga = true" in err_msg
    assert "terraform -chdir=infra apply" in err_msg
    assert list(tmp_root_1.glob("_gcp_ai_eng_stage_*")) == []
    assert sibling_file.read_text(encoding="utf-8") == "preserve-sibling"

    # 2. Existing .git/ runs `sparse-checkout add` with GIT_TERMINAL_PROMPT=0 and timeout=15
    _, tmp_root_2 = _reset_case("case_2_sparse_add")
    repo_root_2 = tmp_root_2 / "_gcp_ai_eng"
    (repo_root_2 / ".git").mkdir(parents=True)
    target_2 = repo_root_2 / sparse_target
    calls_2: list[tuple[list[str], dict[str, Any]]] = []

    def _sparse_add_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls_2.append((list(cmd), dict(kwargs)))
        if cmd[-3:] == ["sparse-checkout", "add", sparse_target]:
            (target_2 / "kc_ai_lab").mkdir(parents=True, exist_ok=True)
            (target_2 / "pyproject.toml").write_text(
                '[project]\nname = "fixture"\ndependencies = []\n',
                encoding="utf-8",
            )
            return subprocess.CompletedProcess(cmd, 0, "", "")
        return subprocess.CompletedProcess(cmd, 1, "", f"unexpected cmd: {cmd}")

    monkeypatch.setattr(subprocess, "run", _sparse_add_run)
    exec(compile(setup_cell2, "case_2", "exec"), {})
    assert len(calls_2) == 1
    cmd_2, kw_2 = calls_2[0]
    assert cmd_2[-3:] == ["sparse-checkout", "add", sparse_target]
    assert kw_2["env"]["GIT_TERMINAL_PROMPT"] == "0"
    assert kw_2["timeout"] == 15

    # 3a. Existing .git/ + KC_AI_REFRESH_CHECKOUT=1 runs sparse-checkout add + pull --ff-only
    _, tmp_root_3 = _reset_case("case_3_refresh")
    repo_root_3 = tmp_root_3 / "_gcp_ai_eng"
    (repo_root_3 / ".git").mkdir(parents=True)
    target_3 = repo_root_3 / sparse_target
    (target_3 / "kc_ai_lab").mkdir(parents=True)
    (target_3 / "pyproject.toml").write_text(
        '[project]\nname = "fixture"\ndependencies = []\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("KC_AI_REFRESH_CHECKOUT", "1")
    calls_3: list[tuple[list[str], dict[str, Any]]] = []

    def _refresh_ok_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls_3.append((list(cmd), dict(kwargs)))
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(subprocess, "run", _refresh_ok_run)
    exec(compile(setup_cell2, "case_3a", "exec"), {})
    assert len(calls_3) == 2
    assert calls_3[0][0][-3:] == ["sparse-checkout", "add", sparse_target]
    assert calls_3[1][0][-2:] == ["pull", "--ff-only"]
    for _, kw in calls_3:
        assert kw["env"]["GIT_TERMINAL_PROMPT"] == "0"
        assert kw["timeout"] == 15

    # 3b. Failed pull --ff-only against existing valid cache prints non-fatal warning
    monkeypatch.chdir(tmp_path / "case_3_refresh" / "work")
    monkeypatch.setattr(sys, "path", list(base_sys_path))

    def _refresh_fail_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        if cmd[-2:] == ["pull", "--ff-only"]:
            return subprocess.CompletedProcess(cmd, 1, "", "fatal: unable to access github")
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(subprocess, "run", _refresh_fail_run)
    capsys.readouterr()
    exec(compile(setup_cell2, "case_3b", "exec"), {})
    out_3b = capsys.readouterr().out
    assert "Checkout refresh warning (using cached checkout):" in out_3b
    assert "fatal: unable to access github" in out_3b

    # 4. Existing non-git REPO_ROOT + KC_AI_REFRESH_CHECKOUT=1 swaps target cleanly
    _, tmp_root_4 = _reset_case("case_4_nongit_swap")
    repo_root_4 = tmp_root_4 / "_gcp_ai_eng"
    sibling_4 = repo_root_4 / "workshops" / "other-workshop" / "keep.txt"
    sibling_4.parent.mkdir(parents=True)
    sibling_4.write_text("sibling-intact", encoding="utf-8")
    target_4 = repo_root_4 / sparse_target
    (target_4 / "kc_ai_lab").mkdir(parents=True)
    (target_4 / "pyproject.toml").write_text(
        '[project]\nname = "old"\ndependencies = []\n',
        encoding="utf-8",
    )
    (target_4 / "old.txt").write_text("stale", encoding="utf-8")
    monkeypatch.setenv("KC_AI_REFRESH_CHECKOUT", "1")

    def _nongit_swap_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        if "clone" in cmd:
            return subprocess.CompletedProcess(cmd, 0, "", "")
        if cmd[-3:] == ["sparse-checkout", "set", sparse_target]:
            staging_dir = Path(cmd[cmd.index("-C") + 1])
            staged_target = staging_dir / sparse_target
            (staged_target / "kc_ai_lab").mkdir(parents=True, exist_ok=True)
            (staged_target / "pyproject.toml").write_text(
                '[project]\nname = "new"\ndependencies = []\n',
                encoding="utf-8",
            )
            (staged_target / "new.txt").write_text("fresh", encoding="utf-8")
            return subprocess.CompletedProcess(cmd, 0, "", "")
        return subprocess.CompletedProcess(cmd, 1, "", f"unexpected cmd: {cmd}")

    monkeypatch.setattr(subprocess, "run", _nongit_swap_run)
    exec(compile(setup_cell2, "case_4", "exec"), {})
    assert (target_4 / "new.txt").read_text(encoding="utf-8") == "fresh"
    assert not (target_4 / "old.txt").exists()
    assert sibling_4.read_text(encoding="utf-8") == "sibling-intact"
    assert list(tmp_root_4.glob("_gcp_ai_eng_stage_*")) == []

    # 4b. Symlinked checkout guard refuses unsafe symlinked REPO_ROOT
    _, tmp_root_4b = _reset_case("case_4b_symlink_guard")
    outside_dir = tmp_path / "case_4b_outside"
    outside_dir.mkdir()
    (tmp_root_4b / "_gcp_ai_eng").symlink_to(outside_dir)
    with pytest.raises(RuntimeError, match="Refusing to use symlinked checkout path"):
        exec(compile(setup_cell2, "case_4b", "exec"), {})

    # 5. Repeat-notebook cache hit runs 0 git calls and orders LESSON_DIR before WORKSHOP_DIR
    _, tmp_root_5 = _reset_case("case_5_cache_hit")
    target_5 = tmp_root_5 / "_gcp_ai_eng" / sparse_target
    (target_5 / "kc_ai_lab").mkdir(parents=True)
    (target_5 / "pyproject.toml").write_text(
        '[project]\nname = "cached"\ndependencies = []\n',
        encoding="utf-8",
    )
    lesson_dir_5 = target_5 / lesson_rel
    lesson_dir_5.mkdir(parents=True)
    calls_5: list[list[str]] = []

    def _no_subprocess_expected(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls_5.append(list(cmd))
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(subprocess, "run", _no_subprocess_expected)
    ns_5: dict[str, Any] = {}
    exec(compile(lesson_cell2, "case_5", "exec"), ns_5)
    assert calls_5 == [], f"Expected 0 subprocess calls on cache hit, got {calls_5}"
    assert ns_5["WORKSHOP_DIR"] == target_5.resolve()
    assert ns_5["LESSON_DIR"] == lesson_dir_5.resolve()
    assert sys.path[0] == str(lesson_dir_5.resolve())
    assert sys.path[1] == str(target_5.resolve())


def test_cells2_pip_security_specifiers_and_invalidate_caches(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify pip skip list, PEP 508 flag rejection, `--`, specifiers, InvalidVersion, and cache invalidation."""
    _ensure_kc_ai_lab_imported()
    monkeypatch.setattr(sys, "path", list(sys.path))
    _isolate_cloud_env(monkeypatch)

    work_dir = tmp_path / "work"
    tmp_root = tmp_path / "tmp"
    work_dir.mkdir()
    tmp_root.mkdir()
    monkeypatch.chdir(work_dir)
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(tmp_root))

    target = tmp_root / "_gcp_ai_eng" / "workshops" / "knowledge-catalog-conversational-ai"
    (target / "kc_ai_lab").mkdir(parents=True)
    (target / "pyproject.toml").write_text(
        "\n".join(
            [
                "[project]",
                'name = "kc-pip-security-fixture"',
                "dependencies = [",
                '    "ipykernel",',
                '    "jupyter",',
                '    "jupyterlab",',
                '    "--index-url=https://evil.example",',
                '    "google-cloud-dataplex>=2.22.0",',
                '    "google-adk[bigquery-analytics,gcp,mcp,toolbox]==2.15.0",',
                '    "google-genai>=2.34.0",',
                '    "pydantic>=2.12.0",',
                "]",
                "",
            ]
        ),
        encoding="utf-8",
    )

    def _stub_version(dist: str) -> str:
        if dist == "google-adk":
            return "2.15.0"
        if dist == "toolbox-adk":
            raise im.PackageNotFoundError(dist)
        if dist == "google-cloud-dataplex":
            return "2.10.0"
        if dist == "google-genai":
            return "2.35.0a1"
        if dist == "pydantic":
            return "not-a-pep440-version!!!"
        return "99.0.0"

    monkeypatch.setattr(im, "version", _stub_version)

    real_invalidate = importlib.invalidate_caches
    invalidate_calls = 0

    def _spy_invalidate() -> None:
        nonlocal invalidate_calls
        invalidate_calls += 1
        real_invalidate()

    monkeypatch.setattr(importlib, "invalidate_caches", _spy_invalidate)

    pip_calls: list[list[str]] = []

    def _stub_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        pip_calls.append(list(cmd))
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(subprocess, "run", _stub_run)

    setup_nb = WORKSHOP_ROOT / "00_setup_and_knowledge_catalog_compass.ipynb"
    setup_cell2 = _load_cell_source(setup_nb, 2)
    exec(compile(setup_cell2, "pip_security", "exec"), {})

    assert len(pip_calls) == 1, f"Expected 1 pip call, got {pip_calls}"
    pip_cmd = pip_calls[0]
    assert "--" in pip_cmd, f"Expected `--` separator in pip argv: {pip_cmd}"
    sep_idx = pip_cmd.index("--")
    pkg_specs = pip_cmd[sep_idx + 1 :]

    assert pip_cmd[:5] == [sys.executable, "-m", "pip", "install", "-q"]
    assert all(not spec.startswith("-") for spec in pkg_specs), (
        f"Flag-like token leaked past `--`: {pkg_specs}"
    )
    for forbidden in (
        "ipykernel",
        "jupyter",
        "jupyterlab",
        "--index-url=https://evil.example",
    ):
        assert forbidden not in pip_cmd, f"Forbidden token {forbidden!r} found in pip argv"

    assert "toolbox-adk" in pkg_specs
    assert "google-cloud-dataplex>=2.22.0" in pkg_specs
    assert "pydantic>=2.12.0" in pkg_specs
    assert "google-genai>=2.34.0" not in pkg_specs
    assert "google-adk[bigquery-analytics,gcp,mcp,toolbox]==2.15.0" not in pkg_specs
    assert invalidate_calls >= 1, "Expected importlib.invalidate_caches() on pip success"


def test_documentation_terraform_and_runtime_params_synced() -> None:
    """Guard against drift across Terraform vars/outputs/APIs, CLI flags, env vars, and docs."""
    infra_dir = WORKSHOP_ROOT / "infra"
    main_tf = (infra_dir / "main.tf").read_text(encoding="utf-8")
    vars_tf = (infra_dir / "variables.tf").read_text(encoding="utf-8")
    outputs_tf = (infra_dir / "outputs.tf").read_text(encoding="utf-8")

    infra_readme = (infra_dir / "README.md").read_text(encoding="utf-8")
    root_readme = (WORKSHOP_ROOT / "README.md").read_text(encoding="utf-8")
    env_example = (WORKSHOP_ROOT / ".env.example").read_text(encoding="utf-8")
    instructor_guide = (WORKSHOP_ROOT / "INSTRUCTOR_GUIDE.md").read_text(encoding="utf-8")

    # 1. Every Terraform variable (27) and output (10) is documented in infra/README.md
    tf_vars = re.findall(r'^variable\s+"([^"]+)"\s*\{', vars_tf, re.MULTILINE)
    assert len(tf_vars) == 27, f"Expected 27 Terraform variables, found {len(tf_vars)}"
    missing_vars = [v for v in tf_vars if f"`{v}`" not in infra_readme]
    assert not missing_vars, f"Terraform variables undocumented in infra/README.md: {missing_vars}"

    tf_outputs = re.findall(r'^output\s+"([^"]+)"\s*\{', outputs_tf, re.MULTILINE)
    assert len(tf_outputs) == 10, f"Expected 10 Terraform outputs, found {len(tf_outputs)}"
    missing_outputs = [o for o in tf_outputs if f"`{o}`" not in infra_readme]
    assert not missing_outputs, (
        f"Terraform outputs undocumented in infra/README.md: {missing_outputs}"
    )

    # 2. Every core API (21) and optional API (6) in infra/main.tf is documented in infra/README.md
    core_match = re.search(r"core_workshop_apis\s*=\s*toset\(\[(.*?)\]\)", main_tf, re.DOTALL)
    assert core_match is not None, "Missing local.core_workshop_apis in infra/main.tf"
    core_apis = re.findall(r'"([a-z0-9.-]+\.googleapis\.com)"', core_match.group(1))
    assert len(core_apis) == 21, f"Expected 21 core APIs, found {len(core_apis)}"
    missing_core_apis = [api for api in core_apis if f"`{api}`" not in infra_readme]
    assert not missing_core_apis, (
        f"Core APIs undocumented in infra/README.md: {missing_core_apis}"
    )

    opt_match = re.search(r"optional_apis\s*=\s*setunion\((.*?)\n\s*\)", main_tf, re.DOTALL)
    assert opt_match is not None, "Missing local.optional_apis in infra/main.tf"
    optional_apis = re.findall(r'"([a-z0-9.-]+\.googleapis\.com)"', opt_match.group(1))
    assert len(optional_apis) == 6, f"Expected 6 optional APIs, found {len(optional_apis)}"
    missing_opt_apis = [api for api in optional_apis if f"`{api}`" not in infra_readme]
    assert not missing_opt_apis, (
        f"Optional APIs undocumented in infra/README.md: {missing_opt_apis}"
    )

    # 3. Lifecycle CLI flags are documented in infra/README.md
    for flag in ("--dry-run", "--skip-object-table", "--owner", "--all"):
        assert flag in infra_readme, f"Lifecycle CLI flag {flag!r} missing from infra/README.md"

    # 4. All 8 extra user-settable env vars appear in both README.md and .env.example
    extra_env_vars = (
        "GCP_PROJECT_ID",
        "GCLOUD_PROJECT",
        "CLOUDSDK_CORE_PROJECT",
        "KC_AI_REFRESH_CHECKOUT",
        "GCP_AI_ENG_REPO_ROOT",
        "KC_AI_LAB_LEDGER_PATH",
        "DOTENV_PATH",
        "KC_AI_STUDIO_OFFLINE",
    )
    for key in extra_env_vars:
        assert key in root_readme, f"Env var {key!r} missing from README.md"
        assert key in env_example, f"Env var {key!r} missing from .env.example"

    # 5. Zero stale "seven optional" or "7 optional" toggle counts across workshop Markdown
    stale_toggle_re = re.compile(r"\b(?:seven|7)\s+optional\b", re.IGNORECASE)
    stale_hits: list[str] = []
    for md_path in _iter_workshop_files(".md"):
        text = md_path.read_text(encoding="utf-8")
        if stale_toggle_re.search(text):
            stale_hits.append(md_path.relative_to(WORKSHOP_ROOT).as_posix())
    assert not stale_hits, f"Stale 7-optional toggle count found in: {stale_hits}"

    # 6. INSTRUCTOR_GUIDE.md does not contain the broken bare sha256sum command
    assert "sha256sum -c tests/e2e/MANIFEST.sha256" not in instructor_guide, (
        "INSTRUCTOR_GUIDE.md still contains broken bare sha256sum -c tests/e2e/MANIFEST.sha256"
    )
    assert (
        "workshops/knowledge-catalog-conversational-ai/tests/e2e/MANIFEST.sha256"
        in instructor_guide
    )
