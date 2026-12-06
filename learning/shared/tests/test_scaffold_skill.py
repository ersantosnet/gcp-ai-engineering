"""Unit and integration tests for the repo-notebook-creator workspace skill."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import nbformat
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
SKILL_DIR = REPO_ROOT / ".gemini" / "skills" / "repo-notebook-creator"
SCAFFOLD_SCRIPT = SKILL_DIR / "scripts" / "scaffold_notebook.py"
TOOLS_DIR = REPO_ROOT / "learning" / "shared" / "tools"
sys.path.insert(0, str(TOOLS_DIR))

import _common  # noqa: E402
import check_links  # noqa: E402
import lint_notebooks  # noqa: E402


def test_skill_frontmatter_and_progressive_disclosure_constraints():
    skill_md = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    assert skill_md.startswith("---\n")
    frontmatter = skill_md.split("---\n", 2)[1]
    m_name = re.search(r"^name:\s*(\S+)\s*$", frontmatter, re.MULTILINE)
    m_desc = re.search(r"^description:\s*(.+)$", frontmatter, re.MULTILINE)
    assert m_name is not None
    assert m_desc is not None
    name = m_name.group(1)
    desc = m_desc.group(1).strip()
    assert re.fullmatch(r"[a-z0-9-]+", name)
    assert len(name) <= 64
    assert name == "repo-notebook-creator"
    assert 40 <= len(desc) <= 1024
    assert len(skill_md.splitlines()) <= 170
    assert (SKILL_DIR / "references" / "notebook-standards.md").is_file()
    assert SCAFFOLD_SCRIPT.is_file()
    total_bytes = sum(p.stat().st_size for p in SKILL_DIR.rglob("*") if p.is_file())
    assert total_bytes < 100 * 1024


@pytest.mark.parametrize(
    ("profile", "rel_path", "groups_or_pkgs", "bq_studio", "expected_badges"),
    [
        (
            "learning-cpu",
            "learning/01-exploratory-data-analysis/08_custom_cpu.ipynb",
            "eda",
            False,
            ("Open in Colab", "View on GitHub"),
        ),
        (
            "learning-express",
            "learning/01-exploratory-data-analysis/08_custom_express.ipynb",
            "eda",
            False,
            ("Open in Colab", "View on GitHub"),
        ),
        (
            "learning-cloud",
            "learning/01-exploratory-data-analysis/09_scale_on_gcp_custom.ipynb",
            "eda,gcp",
            True,
            (
                "Open in Colab",
                "Open in Colab Enterprise",
                "Open in Vertex AI Workbench",
                "Open in BigQuery Studio",
                "View on GitHub",
            ),
        ),
        (
            "workshop-local",
            "workshops/machine-learning/01-intro/demo.ipynb",
            "numpy,scikit-learn",
            False,
            ("Open in Colab", "View on GitHub"),
        ),
        (
            "workshop-gcp",
            "workshops/bigquery-ai-ml-bigframes/01-intro/demo.ipynb",
            "google-cloud-bigquery,bigframes",
            True,
            (
                "Open in Colab",
                "Open in Colab Enterprise",
                "Open in Vertex AI Workbench",
                "Open in BigQuery Studio",
                "View on GitHub",
            ),
        ),
        (
            "workshop-gcp",
            "workshops/gcp-lakehouse-architecture/01_foundations/01.1_intro/demo.ipynb",
            "google-cloud-bigquery,pyiceberg",
            True,
            (
                "Open in Colab",
                "Open in Colab Enterprise",
                "Open in Vertex AI Workbench",
                "Open in BigQuery Studio",
                "View on GitHub",
            ),
        ),
    ],
)
def test_scaffold_notebook_all_five_profiles(tmp_path, profile, rel_path, groups_or_pkgs, bq_studio, expected_badges):
    cmd = [
        sys.executable,
        str(SCAFFOLD_SCRIPT),
        "--profile",
        profile,
        "--repo-root",
        str(tmp_path),
        "--path",
        rel_path,
        "--title",
        "Test Scaffolded Notebook",
        "--verify",
    ]
    if profile.startswith("learning-"):
        cmd.extend(["--groups", groups_or_pkgs])
    else:
        cmd.extend(["--packages", groups_or_pkgs])
    if bq_studio:
        cmd.append("--bigquery-studio")

    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stdout + proc.stderr

    nb_path = tmp_path / rel_path
    assert nb_path.is_file()
    nb = nbformat.read(nb_path, as_version=4)

    # Cell 0: collapsed Apache-2.0 Copyright & License + LinkedIn
    assert nb.cells[0].cell_type == "code"
    assert nb.cells[0].metadata.get("tags") == ["license"]
    assert nb.cells[0].metadata.get("cellView") == "form"
    assert _common.AUTHOR_NAME in nb.cells[0].source
    assert _common.AUTHOR_LINKEDIN in nb.cells[0].source
    assert "Apache License, Version 2.0" in nb.cells[0].source

    # Cell 1: badges + single visible clickable Author LinkedIn
    assert nb.cells[1].cell_type == "markdown"
    header = nb.cells[1].source
    assert _common.AUTHOR_MARKDOWN in header
    assert header.count(_common.AUTHOR_MARKDOWN) == 1
    assert header.count("**Author:**") == 1
    assert "<table align=" not in header
    assert rel_path in header
    for badge in expected_badges:
        assert badge in header

    # Cell 2: 5-runtime setup cell tagged ['setup']
    assert nb.cells[2].cell_type == "code"
    assert "setup" in nb.cells[2].metadata.get("tags", [])
    assert "/content/_gcp_ai_eng" not in nb.cells[2].source
    if profile.startswith("learning-"):
        assert 'importlib.util.find_spec("learnkit") is None' in nb.cells[2].source
        assert "tempfile.gettempdir()" in nb.cells[2].source
    if profile in ("learning-cloud", "workshop-gcp"):
        all_code = "\n".join(c.source for c in nb.cells if c.cell_type == "code")
        assert 'os.environ.get("VERTEX_PRODUCT") != "COLAB_ENTERPRISE"' in all_code

    # Link checker must pass with 0 broken links
    link_errors: list[str] = []
    check_links.check_file(nb_path, external=False, errors=link_errors, seen_external={})
    assert link_errors == []

    # Linter check on learning-* profiles
    if profile.startswith("learning-"):
        assert not (tmp_path / "learning" / ".authoring").exists()
        rep = lint_notebooks.Report()
        lint_notebooks.lint_notebook(nb_path, rep, allow_unexecuted=True, forbidden=[])
        assert rep.errors == [], "\n".join(rep.errors)

    # Ruff check on generated notebook
    ruff_bin = REPO_ROOT / "learning" / ".venv" / "bin" / "ruff"
    ruff_proc = subprocess.run(
        [str(ruff_bin), "check", "--config", str(REPO_ROOT / "learning" / "pyproject.toml"), str(nb_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert ruff_proc.returncode == 0, ruff_proc.stdout + ruff_proc.stderr


def test_upgrade_boilerplate_mode_is_idempotent(tmp_path):
    nb_path = tmp_path / "workshops" / "demo_upgrade.ipynb"
    nb_path.parent.mkdir(parents=True)
    nb = nbformat.v4.new_notebook()
    nb.cells = [
        nbformat.v4.new_markdown_cell("# Existing Workshop Lesson\n\nBody intro."),
        nbformat.v4.new_code_cell("x = 42\nprint(x)"),
    ]
    nb.cells[1].execution_count = 1
    nbformat.write(nb, nb_path)

    for _ in range(2):
        proc = subprocess.run(
            [
                sys.executable,
                str(SCAFFOLD_SCRIPT),
                "--upgrade-boilerplate",
                "--cloud-badges",
                "--repo-root",
                str(tmp_path),
                "--path",
                str(nb_path),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stdout + proc.stderr

    upgraded = nbformat.read(nb_path, as_version=4)
    assert len(upgraded.cells) == 3
    assert upgraded.cells[0].metadata.get("tags") == ["license"]
    assert _common.AUTHOR_LINKEDIN in upgraded.cells[0].source
    assert _common.AUTHOR_MARKDOWN in upgraded.cells[1].source
    assert upgraded.cells[1].source.count("**Author:**") == 1
    assert "Open in Colab Enterprise" in upgraded.cells[1].source
    assert upgraded.cells[2].execution_count == 1


def test_upgrade_boilerplate_workshop_dedupes_author_and_stamps_setup_cell(tmp_path):
    nb_path = tmp_path / "workshops" / "bigquery-ai-ml-bigframes" / "01-intro" / "demo.ipynb"
    nb_path.parent.mkdir(parents=True)
    nb = nbformat.v4.new_notebook()
    nb.cells = [
        nbformat.v4.new_markdown_cell(
            f"# BigQuery AI Lesson\n\n{_common.AUTHOR_MARKDOWN}\n\n{_common.AUTHOR_MARKDOWN}\n\nBody intro."
        ),
        nbformat.v4.new_code_cell("x = 42\nprint(x)"),
    ]
    nb.cells[1].execution_count = 7
    nb.cells[1].outputs = [nbformat.v4.new_output("stream", name="stdout", text="42\n")]
    nbformat.write(nb, nb_path)

    for _ in range(2):
        proc = subprocess.run(
            [
                sys.executable,
                str(SCAFFOLD_SCRIPT),
                "--upgrade-boilerplate",
                "--repo-root",
                str(tmp_path),
                "--path",
                str(nb_path),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stdout + proc.stderr

    upgraded = nbformat.read(nb_path, as_version=4)
    assert len(upgraded.cells) == 4
    assert upgraded.cells[0].metadata.get("tags") == ["license"]
    assert upgraded.cells[0].execution_count is None
    assert upgraded.cells[0].outputs == []
    assert upgraded.cells[1].source.count("**Author:**") == 1
    assert "Open in BigQuery Studio" in upgraded.cells[1].source
    assert "setup" in upgraded.cells[2].metadata.get("tags", [])
    assert "tempfile.gettempdir()" in upgraded.cells[2].source
    # bigquery-ai-ml-bigframes preserves executed code-cell outputs (Cell 0 remains clean).
    assert upgraded.cells[3].execution_count == 7
    assert upgraded.cells[3].outputs and upgraded.cells[3].outputs[0].get("text") == "42\n"

    # Clean-output workshops (e.g. bigquery-graph) must still strip executed outputs on upgrade.
    clean_path = tmp_path / "workshops" / "bigquery-graph" / "01-intro" / "demo.ipynb"
    clean_path.parent.mkdir(parents=True)
    nbformat.write(nb, clean_path)
    proc_clean = subprocess.run(
        [
            sys.executable,
            str(SCAFFOLD_SCRIPT),
            "--upgrade-boilerplate",
            "--repo-root",
            str(tmp_path),
            "--path",
            str(clean_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_clean.returncode == 0, proc_clean.stdout + proc_clean.stderr
    upgraded_clean = nbformat.read(clean_path, as_version=4)
    assert upgraded_clean.cells[3].execution_count is None
    assert upgraded_clean.cells[3].outputs == []
