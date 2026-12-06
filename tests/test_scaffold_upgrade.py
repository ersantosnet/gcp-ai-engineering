"""Unit tests for .gemini/skills/repo-notebook-creator/scripts/scaffold_notebook.py."""

from __future__ import annotations

import ast
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import types
from contextlib import redirect_stdout
from pathlib import Path

import nbformat
import pytest

from tests.conftest import make_unittest_loader, resolve_harness_path
from tools import check_notebooks

REPO_ROOT = Path(__file__).resolve().parent.parent
SCAFFOLD_SCRIPT = resolve_harness_path("skills", "repo-notebook-creator", "scripts", "scaffold_notebook.py")
RUFF_BIN = REPO_ROOT / "learning" / ".venv" / "bin" / "ruff"
LEARNING_PYPROJECT = REPO_ROOT / "learning" / "pyproject.toml"


def _load_scaffold_module() -> types.ModuleType:
    if not SCAFFOLD_SCRIPT.is_file():
        pytest.skip(f"Missing local skill script: {SCAFFOLD_SCRIPT}")
    prev = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location("_scaffold_notebook_test_mod", SCAFFOLD_SCRIPT)
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.dont_write_bytecode = prev


def test_upgrade_boilerplate_is_idempotent_across_three_runs_and_preserves_future_and_bq_magic(
    tmp_path: Path,
) -> None:
    mod = _load_scaffold_module()
    nb_path = tmp_path / "workshops" / "bigquery-ai-ml-bigframes" / "01_foundations" / "01_intro.ipynb"
    nb_path.parent.mkdir(parents=True, exist_ok=True)

    legacy_nb = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python"},
        },
        "cells": [
            {
                "cell_type": "markdown",
                "metadata": {},
                "source": [
                    "# 01.1 — BigQuery AI Foundations\n\n",
                    '<table align="left"><tr><td><a href="https://example.com">old</a></td></tr></table>\n\n',
                    "**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)\n\n",
                    "**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)\n\n",
                    "**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)\n\n",
                    "Hands-on walkthrough of `AI.GENERATE`.",
                ],
            },
            {
                "cell_type": "code",
                "metadata": {},
                "execution_count": 9,
                "outputs": [{"output_type": "stream", "name": "stdout", "text": ["stale output\n"]}],
                "source": [
                    "from __future__ import annotations\n\n",
                    "VALUE: int = 42\n",
                ],
            },
            {
                "cell_type": "code",
                "metadata": {},
                "execution_count": 10,
                "outputs": [],
                "source": [
                    "%%bigquery --project $PROJECT_ID\n",
                    "SELECT 1 AS health_check;\n",
                ],
            },
        ],
    }
    nb_path.write_text(json.dumps(legacy_nb, indent=2), encoding="utf-8")

    snapshots: list[bytes] = []
    for _ in range(3):
        rc = mod.main(["--upgrade-boilerplate", "--repo-root", str(tmp_path), "--path", str(nb_path)])
        assert rc == 0
        snapshots.append(nb_path.read_bytes())

    assert snapshots[0] == snapshots[1] == snapshots[2]

    upgraded = nbformat.read(nb_path, as_version=4)
    assert len(upgraded.cells) == 5
    assert "license" in upgraded.cells[0].metadata.get("tags", [])
    assert upgraded.cells[1].source.count("**Author:**") == 1
    assert "Open in BigQuery Studio" in upgraded.cells[1].source
    assert "setup" in upgraded.cells[2].metadata.get("tags", [])

    # Critical: Cell 3 keeps `from __future__ import annotations` as its very first statement,
    # and Cell 4 keeps `%%bigquery` on line 1.
    assert upgraded.cells[3].source.splitlines()[0] == "from __future__ import annotations"
    ast.parse(upgraded.cells[3].source)
    assert upgraded.cells[4].source.splitlines()[0].startswith("%%bigquery")
    # bigquery-ai-ml-bigframes preserves executed code-cell outputs while keeping Cell 0 clean.
    assert upgraded.cells[0].outputs == [] and upgraded.cells[0].execution_count is None
    assert upgraded.cells[3].execution_count == 9
    assert upgraded.cells[3].outputs and upgraded.cells[3].outputs[0].get("text") == "stale output\n"
    assert upgraded.cells[4].execution_count == 10
    assert check_notebooks.check_notebook_file(nb_path) == []

    # Clean-output workshops (e.g. bigquery-graph) must still strip executed outputs on upgrade.
    clean_nb_path = tmp_path / "workshops" / "bigquery-graph" / "01_foundations" / "01_intro.ipynb"
    clean_nb_path.parent.mkdir(parents=True, exist_ok=True)
    clean_nb_path.write_text(json.dumps(legacy_nb, indent=2), encoding="utf-8")
    assert mod.main(["--upgrade-boilerplate", "--repo-root", str(tmp_path), "--path", str(clean_nb_path)]) == 0
    upgraded_clean = nbformat.read(clean_nb_path, as_version=4)
    assert all(
        c.outputs == [] and c.execution_count is None for c in upgraded_clean.cells if c.cell_type == "code"
    )
    assert check_notebooks.check_notebook_file(clean_nb_path) == []


@pytest.mark.parametrize(
    ("profile", "rel_path", "expected_badges", "expected_loc"),
    [
        ("workshop-gcp", "workshops/bigquery-graph/01_gql/lab.ipynb", 5, 'LOCATION = "US"'),
        ("workshop-gcp", "workshops/gcp-lakehouse-architecture/01_lakehouse/01.1_arch/demo.ipynb", 5, 'LOCATION = "us-central1"'),
        ("workshop-gcp", "workshops/knowledge-catalog-conversational-ai/01_catalog/01.1_core/demo.ipynb", 5, 'LOCATION = "global"'),
        ("workshop-gcp", "workshops/ai-native-harness-engineering/01_arch/lab.ipynb", 4, 'LOCATION = "global"'),
        ("workshop-gcp", "workshops/model-armor/01_templates/lab.ipynb", 4, 'LOCATION = "us-central1"'),
        ("workshop-local", "workshops/machine-learning/01_pipelines/lab.ipynb", 2, "SEED = 42"),
    ],
)
def test_scaffold_workshop_tiers_pass_check_notebooks_and_ruff(
    tmp_path: Path,
    profile: str,
    rel_path: str,
    expected_badges: int,
    expected_loc: str,
) -> None:
    mod = _load_scaffold_module()
    nb_path = tmp_path / rel_path
    rc = mod.main(
        [
            "--profile",
            profile,
            "--repo-root",
            str(tmp_path),
            "--path",
            str(nb_path),
            "--title",
            "Tier Verification Lab",
        ]
    )
    assert rc == 0
    assert check_notebooks.check_notebook_file(nb_path) == []

    nb = nbformat.read(nb_path, as_version=4)
    assert nb.cells[1].source.count("<a href=") == expected_badges
    assert expected_loc in nb.cells[2].source
    if "machine-learning" in rel_path:
        assert "PROJECT_ID" not in nb.cells[2].source
    if "model-armor" in rel_path:
        assert 'os.environ["MODEL_ARMOR_LOCATION"] = LOCATION' in nb.cells[2].source
    if "gcp-lakehouse-architecture" in rel_path:
        assert 'os.environ["BQ_LOCATION"] = BQ_LOCATION' in nb.cells[2].source
        assert 'PUBLIC_LAKEHOUSE_LOCATION = "US"' in nb.cells[2].source

    if RUFF_BIN.is_file() and LEARNING_PYPROJECT.is_file():
        res = subprocess.run(  # noqa: S603, RUF100
            [str(RUFF_BIN), "check", "--config", str(LEARNING_PYPROJECT), str(nb_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, res.stdout + res.stderr


def _exec_setup_code(code: str) -> tuple[dict[str, object], str]:
    ns: dict[str, object] = {"__name__": "__main__"}
    buf = io.StringIO()
    with redirect_stdout(buf):
        exec(compile(code, "<workshop-cell-2>", "exec"), ns)  # noqa: S102
    return ns, buf.getvalue()


def test_workshop_cell2_local_dotenv_placeholder_skip_and_project_masking(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    mod = _load_scaffold_module()
    ws_dir = tmp_path / "workshops" / "model-armor"
    lesson_dir = ws_dir / "01_templates"
    lesson_dir.mkdir(parents=True)
    (ws_dir / "pyproject.toml").write_text('[project]\nname = "ma"\ndependencies = []\n', encoding="utf-8")
    (ws_dir / ".env.example").write_text("GOOGLE_CLOUD_PROJECT=your-project-id\n", encoding="utf-8")
    (ws_dir / ".env").write_text(
        "GOOGLE_CLOUD_PROJECT=erisantos-sandbox-45\nMODEL_ARMOR_LOCATION=us-west1\n",
        encoding="utf-8",
    )

    monkeypatch.chdir(lesson_dir)
    for key in (
        "GCP_AI_ENG_REPO_ROOT",
        "GOOGLE_CLOUD_PROJECT",
        "GCP_PROJECT_ID",
        "CLOUDSDK_CORE_PROJECT",
        "GOOGLE_CLOUD_LOCATION",
        "GOOGLE_CLOUD_REGION",
        "MODEL_ARMOR_LOCATION",
        "VERTEX_PRODUCT",
        "DL_ANACONDA_HOME",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.delitem(sys.modules, "google.colab", raising=False)

    def _forbid_subprocess(*_a: object, **_kw: object) -> None:
        raise AssertionError("Local checkout must never spawn subprocesses")

    monkeypatch.setattr(subprocess, "run", _forbid_subprocess)

    setup_src = mod._build_workshop_setup_source(
        ws_name="model-armor",
        rel_lesson_dir="01_templates",
        include_gcp_preflight=True,
        default_location="us-central1",
    )
    ns, out = _exec_setup_code(setup_src)

    assert ns["PROJECT_ID"] == "erisantos-sandbox-45"
    assert ns["LOCATION"] == "us-west1"
    assert os.environ["GOOGLE_CLOUD_PROJECT"] == "erisantos-sandbox-45"
    assert os.environ["GCP_PROJECT_ID"] == "erisantos-sandbox-45"
    assert os.environ["MODEL_ARMOR_LOCATION"] == "us-west1"
    assert sys.path[0] == str(lesson_dir.resolve())
    assert sys.path[1] == str(ws_dir.resolve())
    assert "project=eri***45" in out
    assert "erisantos-sandbox-45" not in out

    # Also verify <= 6 character project IDs mask entirely to `***`.
    (ws_dir / ".env").write_text("GOOGLE_CLOUD_PROJECT=proj12\n", encoding="utf-8")
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    monkeypatch.delenv("GCP_PROJECT_ID", raising=False)
    _, short_out = _exec_setup_code(setup_src)
    assert "project=***" in short_out
    assert "proj12" not in short_out


def test_workshop_cell2_colab_consumer_vs_colab_enterprise_and_workbench_mocks(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    mod = _load_scaffold_module()
    ws_dir = tmp_path / "workshops" / "agent-platform-mlops"
    lesson_dir = ws_dir / "01_pipelines"
    lesson_dir.mkdir(parents=True)
    (ws_dir / "pyproject.toml").write_text('[project]\nname = "mlops"\ndependencies = []\n', encoding="utf-8")
    monkeypatch.chdir(lesson_dir)

    setup_src = mod._build_workshop_setup_source(
        ws_name="agent-platform-mlops",
        rel_lesson_dir="01_pipelines",
        include_gcp_preflight=True,
        default_location="us-central1",
    )

    for key in (
        "GOOGLE_CLOUD_PROJECT",
        "GCP_PROJECT_ID",
        "CLOUDSDK_CORE_PROJECT",
        "VERTEX_PRODUCT",
        "DL_ANACONDA_HOME",
    ):
        monkeypatch.delenv(key, raising=False)

    # 1. Consumer Colab: calls auth.authenticate_user() and resolves userdata secret.
    auth_calls: list[str] = []
    google_pkg = types.ModuleType("google")
    google_pkg.__path__ = []  # type: ignore[attr-defined]
    colab_mod = types.ModuleType("google.colab")
    auth_mod = types.ModuleType("google.colab.auth")
    auth_mod.authenticate_user = lambda: auth_calls.append("called")  # type: ignore[attr-defined]
    userdata_mod = types.ModuleType("google.colab.userdata")
    userdata_mod.get = lambda k: "colab-secret-88" if k == "GOOGLE_CLOUD_PROJECT" else None  # type: ignore[attr-defined]
    colab_mod.auth = auth_mod  # type: ignore[attr-defined]
    colab_mod.userdata = userdata_mod  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "google", google_pkg)
    monkeypatch.setitem(sys.modules, "google.colab", colab_mod)
    monkeypatch.setitem(sys.modules, "google.colab.auth", auth_mod)
    monkeypatch.setitem(sys.modules, "google.colab.userdata", userdata_mod)

    ns_consumer, out_consumer = _exec_setup_code(setup_src)
    assert auth_calls == ["called"]
    assert ns_consumer["PROJECT_ID"] == "colab-secret-88"
    assert "project=col***88" in out_consumer
    assert "colab-secret-88" not in out_consumer

    # 2. Colab Enterprise: skips auth.authenticate_user() and resolves google.auth.default().
    auth_calls.clear()
    userdata_mod.get = lambda _k: None  # type: ignore[attr-defined]
    gauth_mod = types.ModuleType("google.auth")
    gauth_mod.default = lambda: (object(), "enterprise-rt-99")  # type: ignore[attr-defined]
    google_pkg.auth = gauth_mod  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "google.auth", gauth_mod)
    monkeypatch.setenv("VERTEX_PRODUCT", "COLAB_ENTERPRISE")
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    monkeypatch.delenv("GCP_PROJECT_ID", raising=False)

    ns_ent, out_ent = _exec_setup_code(setup_src)
    assert auth_calls == []
    assert ns_ent["PROJECT_ID"] == "enterprise-rt-99"
    assert "project=ent***99" in out_ent

    # 3. Vertex AI Workbench (no google.colab in sys.modules, VERTEX_PRODUCT=WORKBENCH_INSTANCE).
    monkeypatch.delitem(sys.modules, "google.colab", raising=False)
    monkeypatch.setenv("VERTEX_PRODUCT", "WORKBENCH_INSTANCE")
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    monkeypatch.delenv("GCP_PROJECT_ID", raising=False)
    gauth_mod.default = lambda: (object(), "workbench-nb-77")  # type: ignore[attr-defined]

    ns_wb, out_wb = _exec_setup_code(setup_src)
    assert ns_wb["PROJECT_ID"] == "workbench-nb-77"
    assert "project=wor***77" in out_wb


def test_workshop_cell2_remote_sparse_clone_installs_only_missing_distributions(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    mod = _load_scaffold_module()
    isolated_cwd = tmp_path / "empty_remote_vm"
    isolated_cwd.mkdir(parents=True)
    fake_tmp = tmp_path / "sys_tmp"
    fake_tmp.mkdir(parents=True)

    monkeypatch.chdir(isolated_cwd)
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(fake_tmp))
    monkeypatch.delenv("GCP_AI_ENG_REPO_ROOT", raising=False)

    recorded_cmds: list[list[str]] = []

    def _fake_run(cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        recorded_cmds.append(list(cmd))
        if "sparse-checkout" in cmd:
            cloned_ws = fake_tmp / "_gcp_ai_eng" / "workshops" / "machine-learning"
            (cloned_ws / "01_pipelines").mkdir(parents=True, exist_ok=True)
            (cloned_ws / "pyproject.toml").write_text(
                '[project]\nname = "ml"\ndependencies = ["pytest>=8.0", "nonexistent-demo-pkg>=1.0", "ipykernel>=6.0"]\n',
                encoding="utf-8",
            )
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(subprocess, "run", _fake_run)

    setup_src = mod._build_workshop_setup_source(
        ws_name="machine-learning",
        rel_lesson_dir="01_pipelines",
        include_gcp_preflight=False,
    )
    ns, _ = _exec_setup_code(setup_src)

    assert ns["REPO_ROOT"] == fake_tmp / "_gcp_ai_eng"
    assert any("clone" in c and "--sparse" in c for c in recorded_cmds)
    pip_cmds = [c for c in recorded_cmds if "pip" in c and "install" in c]
    assert len(pip_cmds) == 1
    assert "nonexistent-demo-pkg>=1.0" in pip_cmds[0]
    assert not any("pytest" in arg for arg in pip_cmds[0])
    assert not any("ipykernel" in arg for arg in pip_cmds[0])


def test_adv_upgrade_preserves_user_html_content_table_in_cell1(tmp_path: Path) -> None:
    mod = _load_scaffold_module()
    nb_path = tmp_path / "workshops" / "model-armor" / "01_templates" / "01_intro.ipynb"
    nb_path.parent.mkdir(parents=True, exist_ok=True)
    user_html_table = (
        "<table>\n"
        "  <tr><th>Tier</th><th>Max Templates</th></tr>\n"
        "  <tr><td>Standard</td><td>100</td></tr>\n"
        "</table>"
    )
    nb = nbformat.v4.new_notebook()
    nb.cells = [
        nbformat.v4.new_markdown_cell(
            "# Model Armor Quotas\n\n"
            '<table align="left"><tr><td><a href="https://example.com">legacy</a></td></tr></table>\n\n'
            f"Overview of quotas:\n\n{user_html_table}\n"
        ),
        nbformat.v4.new_code_cell("quota = 100\nprint(quota)\n"),
    ]
    nbformat.write(nb, nb_path)

    assert mod.main(["--upgrade-boilerplate", "--verify", "--repo-root", str(tmp_path), "--path", str(nb_path)]) == 0
    first_bytes = nb_path.read_bytes()
    assert mod.main(["--upgrade-boilerplate", "--verify", "--repo-root", str(tmp_path), "--path", str(nb_path)]) == 0
    assert nb_path.read_bytes() == first_bytes

    upgraded = nbformat.read(nb_path, as_version=4)
    assert user_html_table in upgraded.cells[1].source
    assert '<table align="left">' not in upgraded.cells[1].source
    assert check_notebooks.check_notebook_file(nb_path) == []


def test_adv_upgrade_learning_upgrades_legacy_bootstrap_without_authoring_source(tmp_path: Path) -> None:
    mod = _load_scaffold_module()
    rel = "learning/01-exploratory-data-analysis/08_sync_test.ipynb"
    nb_path = tmp_path / rel
    assert (
        mod.main(
            [
                "--profile",
                "learning-cpu",
                "--groups",
                "eda",
                "--repo-root",
                str(tmp_path),
                "--path",
                rel,
                "--title",
                "Sync Verification",
            ]
        )
        == 0
    )
    assert not (tmp_path / "learning" / ".authoring").exists()

    nb = nbformat.read(nb_path, as_version=4)
    nb.cells[1].source = nb.cells[1].source + f"\n\n{mod.AUTHOR_MARKDOWN}\n"
    nb.cells[2].metadata.pop("tags", None)
    nb.cells[2].source = (
        'import sys\nif "google.colab" in sys.modules:\n'
        '    _d = "/content/_gcp_ai_eng"\n'
        "import learnkit\n"
        'learnkit.colab_setup(folder="01-exploratory-data-analysis", groups=["eda"])\n\n'
        "import matplotlib.pyplot as plt\n"
        "import numpy as np\n\n"
        "rng = learnkit.setup()\n"
        "FAST_MODE = learnkit.FAST_MODE\n"
    )
    nbformat.write(nb, nb_path)

    assert mod.main(["--upgrade-boilerplate", "--verify", "--repo-root", str(tmp_path), "--path", str(nb_path)]) == 0
    assert not (tmp_path / "learning" / ".authoring").exists()

    upgraded = nbformat.read(nb_path, as_version=4)
    assert "setup" in upgraded.cells[2].metadata.get("tags", [])
    assert "/content/_gcp_ai_eng" not in upgraded.cells[2].source
    assert "tempfile.gettempdir()" in upgraded.cells[2].source
    assert "rng = learnkit.setup()" in upgraded.cells[2].source


def test_adv_upgrade_untagged_license_cell0_demos_setup_and_workshop_tier_lock(tmp_path: Path) -> None:
    mod = _load_scaffold_module()
    demo_path = tmp_path / "demos" / "sample-demo" / "demo_flow.ipynb"
    demo_path.parent.mkdir(parents=True, exist_ok=True)
    nb_demo = nbformat.v4.new_notebook()
    nb_demo.cells = [
        nbformat.v4.new_code_cell("# Copyright 2024 Legacy Header\n# Licensed under the Apache License, Version 2.0\n"),
        nbformat.v4.new_markdown_cell("Intro paragraph without H1 heading."),
    ]
    nbformat.write(nb_demo, demo_path)

    assert mod.main(["--upgrade-boilerplate", "--verify", "--repo-root", str(tmp_path), "--path", str(demo_path)]) == 0
    upgraded_demo = nbformat.read(demo_path, as_version=4)
    assert "license" in upgraded_demo.cells[0].metadata.get("tags", [])
    assert upgraded_demo.cells[1].cell_type == "markdown"
    assert upgraded_demo.cells[1].source.startswith("# Demo Flow")
    assert "setup" in upgraded_demo.cells[2].metadata.get("tags", [])
    assert check_notebooks.check_notebook_file(demo_path, require_clean_outputs=False) == []

    # Mismatched --profile with --verify must be caught by tools/check_notebooks.py,
    # and --upgrade-boilerplate must heal known workshops to their canonical badge tier.
    ml_nb = tmp_path / "workshops" / "machine-learning" / "01_intro" / "lab.ipynb"
    with pytest.raises(subprocess.CalledProcessError):
        mod.main(
            [
                "--profile",
                "workshop-gcp",
                "--verify",
                "--repo-root",
                str(tmp_path),
                "--path",
                str(ml_nb),
                "--title",
                "ML Mismatched Profile",
            ]
        )
    assert (
        mod.main(
            [
                "--upgrade-boilerplate",
                "--cloud-badges",
                "--bigquery-studio",
                "--verify",
                "--repo-root",
                str(tmp_path),
                "--path",
                str(ml_nb),
            ]
        )
        == 0
    )
    assert check_notebooks.check_notebook_file(ml_nb) == []

    ma_nb = tmp_path / "workshops" / "model-armor" / "01_intro" / "lab.ipynb"
    assert (
        mod.main(
            [
                "--profile",
                "workshop-local",
                "--repo-root",
                str(tmp_path),
                "--path",
                str(ma_nb),
                "--title",
                "MA Upgrade Tier Lock",
            ]
        )
        == 0
    )
    assert (
        mod.main(
            [
                "--upgrade-boilerplate",
                "--bigquery-studio",
                "--verify",
                "--repo-root",
                str(tmp_path),
                "--path",
                str(ma_nb),
            ]
        )
        == 0
    )
    assert check_notebooks.check_notebook_file(ma_nb) == []


def test_adv_standalone_learning_bootstrap_fallback_duplicate_cell_ids_and_cli_guards(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    mod = _load_scaffold_module()
    empty_root = tmp_path / "isolated_root"
    empty_root.mkdir(parents=True)
    monkeypatch.setattr(mod, "_detect_repo_root", lambda: empty_root)

    snip_folder = mod._build_learning_colab_bootstrap("01-exploratory-data-analysis", ["eda"], repo_root=empty_root)
    assert '_sparse_dirs = ("learning/shared", "learning/01-exploratory-data-analysis")' in snip_folder
    snip_template = mod._build_learning_colab_bootstrap("NN-folder-name", [], repo_root=empty_root)
    assert '_sparse_dirs = ("learning/shared",)' in snip_template

    nb = nbformat.v4.new_notebook()
    c_a = nbformat.v4.new_code_cell("a = 1")
    c_b = nbformat.v4.new_code_cell("b = 2")
    c_c = nbformat.v4.new_markdown_cell("# C")
    c_a["id"] = "dup-id"
    c_b["id"] = "dup-id"
    c_c["id"] = "invalid id with spaces!"
    nb.cells = [c_a, c_b, c_c]
    mod._normalize_cell_ids(nb, "workshops/machine-learning/01/lab.ipynb")
    ids = [c["id"] for c in nb.cells]
    assert len(set(ids)) == 3
    assert all(check_notebooks.CELL_ID_RE.match(cid) for cid in ids)

    ext_rel = mod._resolve_rel_repo_path(tmp_path / "ext" / "workshops" / "model-armor" / "01" / "lab.ipynb", empty_root)
    assert ext_rel == "workshops/model-armor/01/lab.ipynb"

    existing = tmp_path / "exists.ipynb"
    existing.write_text("{}", encoding="utf-8")
    for bad_argv in (
        ["--upgrade-boilerplate", "--path", str(tmp_path / "missing.ipynb")],
        ["--path", str(tmp_path / "no_profile.ipynb")],
        ["--profile", "workshop-local", "--path", str(existing)],
        ["--profile", "learning-cloud", "--path", str(tmp_path / "learning/01-x/01_not_cloud.ipynb")],
        ["--profile", "learning-cpu", "--path", str(tmp_path / "learning/01-x/bad_name.ipynb")],
    ):
        with pytest.raises(SystemExit):
            mod.main(bad_argv)


def test_lakehouse_boilerplate_upgrade_preserves_outputs_and_regional_env(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    mod = _load_scaffold_module()
    ws_dir = tmp_path / "workshops" / "gcp-lakehouse-architecture"
    lesson_dir = ws_dir / "01_foundations" / "01.1_archetypes"
    lesson_dir.mkdir(parents=True)
    (ws_dir / "pyproject.toml").write_text('[project]\nname = "lh"\ndependencies = []\n', encoding="utf-8")

    nb_path = lesson_dir / "demo.ipynb"
    assert (
        mod.main(
            [
                "--profile",
                "workshop-gcp",
                "--repo-root",
                str(tmp_path),
                "--path",
                str(nb_path),
                "--title",
                "01.1 — Lakehouse Archetypes",
            ]
        )
        == 0
    )

    raw = json.loads(nb_path.read_text(encoding="utf-8"))
    raw["cells"][0]["outputs"] = [{"output_type": "stream", "name": "stdout", "text": ["dirty\n"]}]
    raw["cells"][0]["execution_count"] = 99
    raw["cells"][4]["outputs"] = [{"output_type": "stream", "name": "stdout", "text": ["keep_lh\n"]}]
    raw["cells"][4]["execution_count"] = 2
    nb_path.write_text(json.dumps(raw, indent=2), encoding="utf-8")

    snaps: list[bytes] = []
    for _ in range(2):
        assert mod.main(["--upgrade-boilerplate", "--repo-root", str(tmp_path), "--path", str(nb_path)]) == 0
        snaps.append(nb_path.read_bytes())
    assert snaps[0] == snaps[1]

    upgraded = nbformat.read(nb_path, as_version=4)
    assert upgraded.cells[0].outputs == [] and upgraded.cells[0].execution_count is None
    assert upgraded.cells[1].source.count("<a href=") == 5
    assert "Open in BigQuery Studio" in upgraded.cells[1].source
    assert upgraded.cells[4].execution_count == 2
    assert upgraded.cells[4].outputs and upgraded.cells[4].outputs[0].get("text") == "keep_lh\n"
    assert check_notebooks.check_notebook_file(nb_path) == []

    monkeypatch.chdir(lesson_dir)
    for key in (
        "GCP_AI_ENG_REPO_ROOT",
        "GOOGLE_CLOUD_PROJECT",
        "GCP_PROJECT_ID",
        "CLOUDSDK_CORE_PROJECT",
        "GOOGLE_CLOUD_LOCATION",
        "GOOGLE_CLOUD_REGION",
        "BQ_LOCATION",
        "PUBLIC_LAKEHOUSE_LOCATION",
        "VERTEX_PRODUCT",
        "DL_ANACONDA_HOME",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.delitem(sys.modules, "google.colab", raising=False)
    monkeypatch.setenv("GOOGLE_CLOUD_LOCATION", "global")

    setup_src = upgraded.cells[2].source
    ns_default, _ = _exec_setup_code(setup_src)
    assert ns_default["LOCATION"] == "global"
    assert os.environ["GOOGLE_CLOUD_LOCATION"] == "global"
    assert os.environ["GOOGLE_CLOUD_REGION"] == "us-central1"
    assert os.environ["BQ_LOCATION"] == "us-central1"
    assert os.environ["PUBLIC_LAKEHOUSE_LOCATION"] == "US"

    monkeypatch.setenv("GOOGLE_CLOUD_LOCATION", "global")
    monkeypatch.setenv("GOOGLE_CLOUD_REGION", "us-east4")
    _exec_setup_code(setup_src)
    assert os.environ["GOOGLE_CLOUD_LOCATION"] == "global"
    assert os.environ["GOOGLE_CLOUD_REGION"] == "us-east4"


load_tests = make_unittest_loader(__file__)

