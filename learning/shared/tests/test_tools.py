"""Tests for the notebook tools: py2nb, find_notebooks, the linter, the link checker and the executor."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import nbformat
import pytest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
TEMPLATES = Path(__file__).resolve().parents[1] / "templates"
sys.path.insert(0, str(TOOLS))

import _common  # noqa: E402
import check_links  # noqa: E402
import lint_notebooks  # noqa: E402
import py2nb  # noqa: E402

SAMPLE = """# learning-meta: {"folder": "99", "express": true, "cloud": false}
# %% [markdown]
# # Title
#
# Text with `code`.
# %%
x = 1
x + 1
# %% tags=["raises-exception"]
1 / 0
"""

md = nbformat.v4.new_markdown_cell
code = nbformat.v4.new_code_cell


def _write_notebook(path: Path, cells: list, learning: dict | None = None) -> Path:
    nb = nbformat.v4.new_notebook()
    nb.metadata["learning"] = learning or {"folder": "99", "express": False, "cloud": False}
    nb.cells = cells
    nbformat.write(nb, path)
    return path


# --- py2nb ------------------------------------------------------------------------------------
def test_py2nb_parses_metadata_cells_and_tags():
    nb = py2nb.py_to_notebook(SAMPLE)
    assert nb.metadata["learning"] == {"folder": "99", "express": True, "cloud": False}
    assert nb.metadata["kernelspec"]["name"] == "python3"
    assert [c.cell_type for c in nb.cells] == ["markdown", "code", "code"]
    assert nb.cells[0].source == "# Title\n\nText with `code`."
    assert nb.cells[1].source == "x = 1\nx + 1"
    assert nb.cells[2].metadata["tags"] == ["raises-exception"]


def test_py2nb_round_trip_is_stable():
    nb = py2nb.py_to_notebook(SAMPLE)
    again = py2nb.py_to_notebook(py2nb.notebook_to_py(nb))
    assert [c.source for c in again.cells] == [c.source for c in nb.cells]
    assert [c.metadata.get("tags") for c in again.cells] == [c.metadata.get("tags") for c in nb.cells]
    assert again.metadata["learning"] == nb.metadata["learning"]


def test_py2nb_rejects_markdown_lines_without_a_comment_prefix():
    with pytest.raises(ValueError, match="Markdown line"):
        py2nb.py_to_notebook("# %% [markdown]\nnot a comment\n")


# --- find_notebooks ---------------------------------------------------------------------------
def test_find_notebooks_skips_templates_and_authoring_only_when_expanding(tmp_path):
    files = [
        tmp_path / "shared" / "templates" / "notebook_template.ipynb",
        tmp_path / "01-topic" / "01_a.ipynb",
        tmp_path / "01-topic" / "09_scale_on_gcp.ipynb",
        tmp_path / ".authoring" / "01-topic" / "draft.ipynb",
        tmp_path / "01-topic" / ".ipynb_checkpoints" / "01_a-checkpoint.ipynb",
    ]
    for f in files:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("{}", encoding="utf-8")
    assert [p.name for p in _common.find_notebooks([str(tmp_path)])] == ["01_a.ipynb", "09_scale_on_gcp.ipynb"]
    assert [p.name for p in _common.find_notebooks([str(tmp_path)], include_cloud=False)] == ["01_a.ipynb"]
    assert [p.name for p in _common.find_notebooks([str(tmp_path / "shared" / "templates")])] == ["notebook_template.ipynb"]
    assert [p.name for p in _common.find_notebooks([str(files[3])])] == ["draft.ipynb"]  # explicit file kept


def test_folder_number():
    assert _common.folder_number(Path("/x/learning/05-deep-learning/01_a.ipynb")) == "05"
    assert _common.folder_number(Path("/x/learning/shared/tools")) is None


def test_tool_and_learnkit_cache_mappings_agree():
    import learnkit.paths

    assert _common.LIBRARY_CACHE_SUBDIRS == learnkit.paths.LIBRARY_CACHE_SUBDIRS


def test_kernel_env_forces_caches_into_an_explicit_downloads_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HOME", "/somewhere/else")
    env = _common.kernel_env(downloads_dir=tmp_path / "dl", artifacts_dir=tmp_path / "art", threads=3)
    assert env["LEARNKIT_DOWNLOADS_DIR"] == str(tmp_path / "dl")
    assert env["HF_HOME"] == str(tmp_path / "dl" / "huggingface")
    assert env["LEARNKIT_ARTIFACTS_DIR"] == str(tmp_path / "art")
    assert env["OMP_NUM_THREADS"] == "3"
    assert "MPLBACKEND" not in env
    default_env = _common.kernel_env()
    assert default_env["HF_HOME"] == "/somewhere/else"  # existing values win without an override


# --- linter -----------------------------------------------------------------------------------
def test_the_notebook_template_passes_the_linter(tmp_path):
    nb_path = tmp_path / "templates" / "notebook_template.ipynb"
    nb_path.parent.mkdir()
    nbformat.write(py2nb.py_to_notebook((TEMPLATES / "notebook_template.py").read_text(encoding="utf-8")), nb_path)
    rep = lint_notebooks.Report()
    lint_notebooks.lint_notebook(nb_path, rep, allow_unexecuted=True, forbidden=[])
    assert rep.errors == []


def test_linter_flags_secrets_model_ids_missing_sections_and_story_breaks(tmp_path):
    fake_key = "AIza" + "x" * 35  # built at runtime so no key-shaped literal lives in the repo
    nb_path = _write_notebook(tmp_path / "01_bad_example.ipynb", [
        md("# Title\n\nPrerequisites: none · `uv sync` · FAST_MODE"),
        code(f'key = "{fake_key}"'),
        code('MODEL = "gemini-2.5-flash"'),
        code('server.bind("0.0.0.0")'),
    ])
    rep = lint_notebooks.Report()
    lint_notebooks.lint_notebook(nb_path, rep, allow_unexecuted=True, forbidden=["MODEL ="])
    text = "\n".join(rep.errors)
    for needle in ("Google API key", "hard-coded Gemini", "0.0.0.0", "missing section heading",
                   "3+ code cells", "Break-it", "forbidden real identifier"):
        assert needle in text, needle


def test_linter_requires_executed_cells_unless_allowed(tmp_path):
    nb_path = _write_notebook(tmp_path / "01_unexecuted.ipynb", [md("# T\nPrerequisites · uv sync · FAST_MODE"), code("print(1)")])
    rep = lint_notebooks.Report()
    lint_notebooks.lint_notebook(nb_path, rep, allow_unexecuted=False, forbidden=[])
    assert any("not executed" in e for e in rep.errors)
    rep = lint_notebooks.Report()
    lint_notebooks.lint_notebook(nb_path, rep, allow_unexecuted=True, forbidden=[])
    assert not any("not executed" in e for e in rep.errors)


def test_linter_checks_cloud_notebooks(tmp_path):
    nb_path = _write_notebook(
        tmp_path / "09_scale_on_gcp.ipynb",
        [md("# ☁️ Scale it\nPrerequisites · uv sync · FAST_MODE"), md("## ✈️ Pre-flight"), code("%load_ext bigframes"),
         md("## 🧹 Cleanup"), md("## 📚 Go deeper\nhttps://cloud.google.com/bigquery/docs")],
        learning={"folder": "99", "express": False, "cloud": True},
    )
    rep = lint_notebooks.Report()
    lint_notebooks.lint_notebook(nb_path, rep, allow_unexecuted=True, forbidden=[])
    text = "\n".join(rep.errors)
    assert "tagged 'preflight'" in text
    assert "maximum_bytes_billed" in text
    assert "learning-folder" in text


def test_lint_folder_requires_readme_sections_and_challenges(tmp_path):
    folder = tmp_path / "42-topic"
    folder.mkdir()
    (folder / "README.md").write_text("# Topic\n", encoding="utf-8")
    nb = _write_notebook(folder / "01_a.ipynb", [md("# A")])
    rep = lint_notebooks.Report()
    lint_notebooks.lint_folder(folder, rep, {nb: {"express": True}})
    text = "\n".join(rep.errors)
    assert "Official Documentation" in text
    assert "Grounding" in text
    assert "three ⚡" in text
    assert "challenges/" in text


# --- link checker -----------------------------------------------------------------------------
def test_github_slug_matches_github_for_emoji_headings():
    assert check_links.github_slug("🧠 Intuition") == "-intuition"
    assert check_links.github_slug("Section ✅ Two") == "section--two"
    assert check_links.github_slug("Use `uv sync` (fast)") == "use-uv-sync-fast"


def test_check_links_reports_broken_links_anchors_and_file_urls(tmp_path):
    (tmp_path / "other.md").write_text("# Other\n", encoding="utf-8")
    doc = tmp_path / "README.md"
    doc.write_text(
        "# My Title\n\n[ok](other.md) [ok2](#my-title) [ok3](other.md#other) [bad](missing.md) "
        "[bad2](#nope) [abs](file:///tmp/x) [web](https://example.com) `[code](ignored.md)`\n\n"
        "```\n[fenced](also-ignored.md)\n```\n",
        encoding="utf-8",
    )
    errors: list[str] = []
    count = check_links.check_file(doc, external=False, errors=errors, seen_external={})
    assert count == 7
    assert len(errors) == 3
    assert any("missing.md" in e for e in errors)
    assert any("#nope" in e for e in errors)
    assert any("file://" in e for e in errors)


def test_check_links_reads_notebook_markdown(tmp_path):
    nb_path = _write_notebook(tmp_path / "01_a.ipynb", [md("# A\n[bad](nowhere.md)"), code("x = '[not](a-link.md)'")])
    errors: list[str] = []
    check_links.check_file(nb_path, external=False, errors=errors, seen_external={})
    assert len(errors) == 1
    assert "nowhere.md" in errors[0]


# --- executor (starts a real kernel) ------------------------------------------------------------
def test_execute_notebooks_runs_and_saves_outputs(tmp_path):
    nb_path = tmp_path / "01_tiny.ipynb"
    nbformat.write(py2nb.py_to_notebook(SAMPLE), nb_path)
    report = tmp_path / "report.json"
    proc = subprocess.run(
        [sys.executable, str(TOOLS / "execute_notebooks.py"), str(nb_path), "--jobs", "1", "--timeout", "120",
         "--report", str(report)],
        capture_output=True, text=True, timeout=300,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert json.loads(report.read_text(encoding="utf-8"))[0]["status"] == "passed"
    executed = nbformat.read(nb_path, as_version=4)
    assert executed.cells[1].execution_count == 1
    assert executed.cells[1].outputs[0]["data"]["text/plain"] == "2"
    assert executed.cells[2].outputs[0]["output_type"] == "error"  # raises-exception honoured


def test_execute_notebooks_fails_on_unexpected_errors(tmp_path):
    nb_path = _write_notebook(tmp_path / "01_broken.ipynb", [md("# Broken"), code("raise RuntimeError('boom')")])
    proc = subprocess.run(
        [sys.executable, str(TOOLS / "execute_notebooks.py"), str(nb_path), "--jobs", "1", "--timeout", "120"],
        capture_output=True, text=True, timeout=300,
    )
    assert proc.returncode == 1
    assert "boom" in proc.stdout


def test_execute_notebooks_runs_later_cleanup_cells_after_a_failure(tmp_path):
    marker = tmp_path / "cleaned.txt"
    cleanup = code(f"open({str(marker)!r}, 'w').write('cleaned')")
    cleanup.metadata["tags"] = ["cleanup"]
    never = code(f"open({str(tmp_path / 'never.txt')!r}, 'w').write('ran')")
    nb_path = _write_notebook(tmp_path / "01_cloud_breaks.ipynb", [
        md("# Breaks halfway"), code("print('created resources')"), code("raise RuntimeError('quota exceeded')"),
        never, cleanup,
    ])
    proc = subprocess.run(
        [sys.executable, str(TOOLS / "execute_notebooks.py"), str(nb_path), "--jobs", "1", "--timeout", "120"],
        capture_output=True, text=True, timeout=300,
    )
    assert proc.returncode == 1  # the failure is still reported ...
    assert "quota exceeded" in proc.stdout
    assert marker.read_text() == "cleaned"  # ... but the cleanup cell after it ran
    assert not (tmp_path / "never.txt").exists()  # ordinary cells after the failure did not


def test_execute_notebooks_merges_consecutive_stream_outputs(tmp_path):
    nb_path = _write_notebook(tmp_path / "01_streams.ipynb", [
        md("# Streams"), code("import sys\nfor i in range(3):\n    print(i)\n    sys.stdout.flush()"),
    ])
    proc = subprocess.run(
        [sys.executable, str(TOOLS / "execute_notebooks.py"), str(nb_path), "--jobs", "1", "--timeout", "120"],
        capture_output=True, text=True, timeout=300,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    outputs = nbformat.read(nb_path, as_version=4).cells[1].outputs
    assert len(outputs) == 1 and outputs[0]["text"] == "0\n1\n2\n"
