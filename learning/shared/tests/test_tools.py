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
    nb = py2nb.py_to_notebook(SAMPLE, name="01_sample.ipynb")
    assert nb.metadata["learning"] == {"folder": "99", "express": True, "cloud": False}
    assert nb.metadata["kernelspec"]["name"] == "python3"
    assert nb.metadata["colab"] == {"toc_visible": True, "name": "01_sample.ipynb"}
    assert [c.cell_type for c in nb.cells] == ["markdown", "code", "code"]
    assert nb.cells[0].source == "# Title\n\nText with `code`."
    assert nb.cells[1].source == "x = 1\nx + 1"
    assert nb.cells[2].metadata["tags"] == ["raises-exception"]


def test_py2nb_sets_form_cellview_on_license_cells_and_round_trips():
    src = f'# %% tags=["license"]\n{_common.LICENSE_CELL_SOURCE}\n\n# %% [markdown]\n# # H1\n'
    nb = py2nb.py_to_notebook(src)
    assert nb.cells[0].metadata["tags"] == ["license"]
    assert nb.cells[0].metadata["cellView"] == "form"
    again = py2nb.py_to_notebook(py2nb.notebook_to_py(nb))
    assert again.cells[0].metadata["cellView"] == "form"
    assert again.cells[0].source == nb.cells[0].source


def test_build_badge_table_tiers():
    cpu_html = _common.build_badge_table("learning/01-exploratory-data-analysis/01_a.ipynb", cloud=False)
    assert "Open in Colab" in cpu_html and "View on GitHub" in cpu_html
    assert "Colab Enterprise" not in cpu_html and "Vertex AI Workbench" not in cpu_html
    cloud_html = _common.build_badge_table(
        "learning/01-exploratory-data-analysis/07_scale_on_gcp_bigquery_eda.ipynb",
        cloud=True,
        bigquery_studio=True,
    )
    for label in ("Open in Colab", "Open in Colab Enterprise", "Open in Vertex AI Workbench", "Open in BigQuery Studio", "View on GitHub"):
        assert label in cloud_html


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


def test_notebook_template_py_and_ipynb_are_byte_identical_with_setup_tag():
    template_py = (TEMPLATES / "notebook_template.py").read_text(encoding="utf-8")
    template_ipynb_raw = json.loads((TEMPLATES / "notebook_template.ipynb").read_text(encoding="utf-8"))
    template_nb = nbformat.read(TEMPLATES / "notebook_template.ipynb", as_version=4)

    first_line = template_py.splitlines()[0]
    assert first_line.startswith('# learning-meta: {"cloud": false, "express": false, "folder": "NN", ')
    meta_dict = json.loads(first_line.removeprefix("# learning-meta: "))
    assert list(meta_dict.keys()) == sorted(meta_dict.keys())
    assert "setup" in template_nb.cells[2].metadata.get("tags", [])
    assert py2nb.notebook_to_py(template_nb) == template_py
    # Also verify raw dict (where cell['source'] is list[str]) round-trips identically:
    assert py2nb.notebook_to_py(nbformat.from_dict(template_ipynb_raw)) == template_py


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
    assert "auth.authenticate_user()" in text
    assert 'os.environ.get("VERTEX_PRODUCT") != "COLAB_ENTERPRISE"' in text
    assert "Open in Colab Enterprise" in text


def test_linter_rejects_duplicate_author_and_legacy_content_bootstrap(tmp_path):
    nb = py2nb.py_to_notebook((TEMPLATES / "notebook_template.py").read_text(encoding="utf-8"))
    nb.metadata["learning"] = {"folder": "01", "express": False, "cloud": False}
    nb.cells[1].source = nb.cells[1].source + f"\n\n{_common.AUTHOR_MARKDOWN}\n"
    nb.cells[2].metadata.pop("tags", None)
    nb.cells[2].source = (
        'import sys\nif "google.colab" in sys.modules:\n'
        '    repo = "/content/_gcp_ai_eng"\n'
        'import learnkit\nlearnkit.colab_setup(folder="01", groups=[])\n'
    )
    nb_path = tmp_path / "01_legacy_bootstrap.ipynb"
    nbformat.write(nb, nb_path)

    rep = lint_notebooks.Report()
    lint_notebooks.lint_notebook(nb_path, rep, allow_unexecuted=True, forbidden=[])
    text = "\n".join(rep.errors)
    assert "no duplicate Author lines" in text
    assert "metadata.tags containing 'setup'" in text
    assert 'importlib.util.find_spec("learnkit") is None' in text
    assert "tempfile.gettempdir()" in text
    assert "'/content/_gcp_ai_eng'" in text


def test_linter_enforces_authoring_percent_sync_under_learning_root(tmp_path, monkeypatch):
    fake_learning = tmp_path / "learning"
    (fake_learning / ".authoring" / "01-topic").mkdir(parents=True)
    (fake_learning / "01-topic").mkdir(parents=True)
    monkeypatch.setattr(lint_notebooks, "LEARNING_ROOT", fake_learning)

    nb = py2nb.py_to_notebook((TEMPLATES / "notebook_template.py").read_text(encoding="utf-8"))
    nb.metadata["learning"] = {"folder": "01", "express": False, "cloud": False}
    nb_path = fake_learning / "01-topic" / "01_synced_sample.ipynb"
    nbformat.write(nb, nb_path)

    # 1. Missing .authoring counterpart is flagged
    rep_missing = lint_notebooks.Report()
    lint_notebooks.lint_notebook(nb_path, rep_missing, allow_unexecuted=True, forbidden=[])
    assert any("missing percent-source counterpart" in e for e in rep_missing.errors)

    # 2. Out-of-sync .authoring counterpart is flagged
    authoring_py = fake_learning / ".authoring" / "01-topic" / "01_synced_sample.py"
    authoring_py.write_text("# drifted\n", encoding="utf-8")
    rep_drift = lint_notebooks.Report()
    lint_notebooks.lint_notebook(nb_path, rep_drift, allow_unexecuted=True, forbidden=[])
    assert any("is out of sync with .ipynb" in e for e in rep_drift.errors)

    # 3. Byte-exact .authoring counterpart passes with 0 errors
    authoring_py.write_text(py2nb.notebook_to_py(nb), encoding="utf-8")
    rep_ok = lint_notebooks.Report()
    lint_notebooks.lint_notebook(nb_path, rep_ok, allow_unexecuted=True, forbidden=[])
    assert rep_ok.errors == []


def test_linter_enforces_comment_only_license_and_linkedin_attribution(tmp_path):
    bad_lic = code("# @title Copyright & License\n# Copyright 2026 Someone Else\nx = 42")
    bad_lic.metadata["tags"] = ["license"]
    bad_lic.metadata["cellView"] = "form"
    nb_path = _write_notebook(
        tmp_path / "01_bad_license.ipynb",
        [bad_lic, md("# 01 · Title\nPrerequisites · uv sync · FAST_MODE")],
    )
    rep = lint_notebooks.Report()
    lint_notebooks.lint_notebook(nb_path, rep, allow_unexecuted=False, forbidden=[])
    text = "\n".join(rep.errors)
    assert "only '#' comment lines" in text
    assert _common.AUTHOR_LINKEDIN in text
    # Executable code sneaking into tags=['license'] is ALSO flagged as unexecuted under Q1:
    assert "cell 0: not executed" in text


def test_comment_only_license_cell_exempt_from_q1_execution_count(tmp_path):
    nb_src = (TEMPLATES / "notebook_template.py").read_text(encoding="utf-8")
    nb = py2nb.py_to_notebook(nb_src)
    # Mark all non-license code cells as executed (including raises-exception output)
    for idx, cell in enumerate(nb.cells):
        if cell.cell_type == "code" and "license" not in cell.metadata.get("tags", []):
            cell.execution_count = idx
            if "raises-exception" in cell.metadata.get("tags", []):
                cell.outputs = [nbformat.v4.new_output("error", ename="ValueError", evalue="boom", traceback=[])]
    nb.metadata["learning"] = {"folder": "01", "express": False, "cloud": False}
    nb_path = tmp_path / "01_executed_sample.ipynb"
    nbformat.write(nb, nb_path)
    rep = lint_notebooks.Report()
    lint_notebooks.lint_notebook(nb_path, rep, allow_unexecuted=False, forbidden=[])
    assert rep.errors == []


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


def test_check_links_reads_notebook_markdown_and_html_badges(tmp_path):
    html = '<a href="missing_badge_target.md"><img src="missing_icon.svg"></a>'
    nb_path = _write_notebook(
        tmp_path / "01_a.ipynb",
        [md(f"# A\n[bad](nowhere.md)\n{html}"), code("x = '[not](a-link.md)'")],
    )
    errors: list[str] = []
    count = check_links.check_file(nb_path, external=False, errors=errors, seen_external={})
    assert count == 3
    assert len(errors) == 3
    assert any("nowhere.md" in e for e in errors)
    assert any("missing_badge_target.md" in e for e in errors)
    assert any("missing_icon.svg" in e for e in errors)


def test_check_links_linkedin_http_999_handling(monkeypatch):
    import urllib.error
    import urllib.request

    def fake_urlopen(req, timeout=20):
        raise urllib.error.HTTPError(req.full_url, 999, "Request denied", hdrs=None, fp=None)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    assert check_links._url_ok(_common.AUTHOR_LINKEDIN) is True
    assert check_links._url_ok("https://example.com/some-page") is False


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


def test_linter_rejects_dirty_license_cell_outputs_and_execution_count(tmp_path):
    nb_src = (TEMPLATES / "notebook_template.py").read_text(encoding="utf-8")
    for idx_mode, allow_unexec in enumerate((True, False)):
        nb = py2nb.py_to_notebook(nb_src)
        nb.metadata["learning"] = {"folder": "01", "express": False, "cloud": False}
        if not allow_unexec:
            for idx, cell in enumerate(nb.cells):
                if cell.cell_type == "code" and "license" not in cell.metadata.get("tags", []):
                    cell.execution_count = idx
                    if "raises-exception" in cell.metadata.get("tags", []):
                        cell.outputs = [
                            nbformat.v4.new_output("error", ename="ValueError", evalue="boom", traceback=[])
                        ]

        nb.cells[0].execution_count = 1
        p_cnt = tmp_path / f"0{idx_mode + 1}_dirty_lic_count.ipynb"
        nbformat.write(nb, p_cnt)
        rep_cnt = lint_notebooks.Report()
        lint_notebooks.lint_notebook(p_cnt, rep_cnt, allow_unexecuted=allow_unexec, forbidden=[])
        assert any("cell 0 (license) must have execution_count=None" in e for e in rep_cnt.errors)

        nb.cells[0].execution_count = None
        nb.cells[0].outputs = [nbformat.v4.new_output("stream", name="stdout", text="stale\n")]
        p_out = tmp_path / f"0{idx_mode + 3}_dirty_lic_outputs.ipynb"
        nbformat.write(nb, p_out)
        rep_out = lint_notebooks.Report()
        lint_notebooks.lint_notebook(p_out, rep_out, allow_unexecuted=allow_unexec, forbidden=[])
        assert any("cell 0 (license) must have empty outputs" in e for e in rep_out.errors)


def test_linter_rejects_non_cone_mode_sparse_checkout_in_setup_cell(tmp_path):
    nb = py2nb.py_to_notebook((TEMPLATES / "notebook_template.py").read_text(encoding="utf-8"))
    nb.metadata["learning"] = {"folder": "01", "express": False, "cloud": False}
    nb.cells[2].source = (
        'import importlib.util\nimport sys\n'
        'if importlib.util.find_spec("learnkit") is None:\n'
        '    import subprocess as _sp, tempfile as _t\n'
        '    _d = _t.gettempdir()\n'
        '    _sp.run(["git", "sparse-checkout", "set", "learning/pyproject.toml", "learning/shared"])\n'
        'import learnkit\nlearnkit.colab_setup(folder="01", groups=[])\n'
    )
    nb_path = tmp_path / "01_bad_cone_mode.ipynb"
    nbformat.write(nb, nb_path)
    rep = lint_notebooks.Report()
    lint_notebooks.lint_notebook(nb_path, rep, allow_unexecuted=True, forbidden=[])
    joined = "\n".join(rep.errors)
    assert "directory paths only in cone mode" in joined
    assert "sparse-checkout add" in joined


def test_execute_notebooks_skips_comment_only_license_cell_and_isolates_runtime(tmp_path):
    import os

    import execute_notebooks

    lic = code(_common.LICENSE_CELL_SOURCE)
    lic.metadata["tags"] = ["license"]
    lic.metadata["cellView"] = "form"
    lic.execution_count = 99
    lic.outputs = [nbformat.v4.new_output("stream", name="stdout", text="stale\n")]

    nb_path = _write_notebook(
        tmp_path / "01_lic_exec.ipynb",
        [
            lic,
            md("# Title"),
            code("x = 40 + 2\nx"),
            code("import os\nos.environ['JUPYTER_RUNTIME_DIR']"),
        ],
    )
    env_before = dict(os.environ)
    res = execute_notebooks.execute_one(str(nb_path), timeout=30, fast_mode=True, threads=1, save=True)
    assert res["status"] == "passed", res["error"]
    assert dict(os.environ) == env_before

    executed = nbformat.read(nb_path, as_version=4)
    assert executed.cells[0].execution_count is None
    assert executed.cells[0].outputs == []
    assert executed.cells[2].execution_count == 1
    assert executed.cells[2].outputs[0]["data"]["text/plain"] == "42"
    assert "learnkit-jupyter-" in executed.cells[3].outputs[0]["data"]["text/plain"]

    bad_lic = code(_common.LICENSE_CELL_SOURCE + "\n1 / 0")
    bad_lic.metadata["tags"] = ["license"]
    bad_lic.metadata["cellView"] = "form"
    bad_path = _write_notebook(tmp_path / "02_illicit_lic.ipynb", [bad_lic, md("# Bad")])
    bad_res = execute_notebooks.execute_one(str(bad_path), timeout=30, fast_mode=True, threads=1, save=True)
    assert bad_res["status"] == "failed"
    assert "ZeroDivisionError" in (bad_res["error"] or "")


def test_adv_linter_forbidden_strings_ignores_bracket_placeholders(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("LEARNKIT_FORBIDDEN_STRINGS", raising=False)
    fake_learning = tmp_path / "learning"
    fake_learning.mkdir(parents=True)
    (fake_learning / ".env").write_text("GOOGLE_CLOUD_PROJECT=[your-project-id]\n", encoding="utf-8")
    monkeypatch.setattr(lint_notebooks, "LEARNING_ROOT", fake_learning)
    assert lint_notebooks._forbidden_strings() == []


@pytest.mark.parametrize(
    "dotenv_line",
    [
        "GCP_PROJECT_ID=erisantos-secret-proj-99",
        "export GOOGLE_CLOUD_PROJECT=erisantos-secret-proj-99",
        "GOOGLE_CLOUD_PROJECT=erisantos-secret-proj-99 # prod project",
        'GOOGLE_CLOUD_PROJECT="erisantos-secret-proj-99" # prod project',
    ],
)
def test_adv_linter_forbidden_strings_catches_gcp_project_id_export_and_comments(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, dotenv_line: str
) -> None:
    monkeypatch.delenv("LEARNKIT_FORBIDDEN_STRINGS", raising=False)
    fake_learning = tmp_path / "learning"
    fake_learning.mkdir(parents=True)
    (fake_learning / ".env").write_text(dotenv_line + "\n", encoding="utf-8")
    monkeypatch.setattr(lint_notebooks, "LEARNING_ROOT", fake_learning)
    assert "erisantos-secret-proj-99" in lint_notebooks._forbidden_strings()


def test_adv_linter_rejects_wrong_repo_relative_badge_target_and_floating_table(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_repo = tmp_path / "repo"
    fake_learning = fake_repo / "learning"
    (fake_learning / "01-topic").mkdir(parents=True)
    monkeypatch.setattr(lint_notebooks, "REPO_ROOT", fake_repo)
    monkeypatch.setattr(lint_notebooks, "LEARNING_ROOT", fake_learning)

    nb = py2nb.py_to_notebook((TEMPLATES / "notebook_template.py").read_text(encoding="utf-8"))
    nb.metadata["learning"] = {"folder": "01", "express": False, "cloud": False}
    nb_path = fake_learning / "01-topic" / "01_wrong_badge.ipynb"
    nbformat.write(nb, nb_path)

    rep1 = lint_notebooks.Report()
    lint_notebooks.lint_notebook(nb_path, rep1, allow_unexecuted=True, forbidden=[])
    assert any("header card launch badges must target" in e for e in rep1.errors)

    correct_badges = _common.build_badge_table("learning/01-topic/01_wrong_badge.ipynb", cloud=False).replace(
        "<table>", '<table align="left">'
    )
    nb.cells[1].source = (
        f"# 01 · Title\n\n{correct_badges}\n\n{_common.AUTHOR_MARKDOWN}\n\n"
        "Prerequisites: none · `uv sync` · `FAST_MODE=1`"
    )
    nbformat.write(nb, nb_path)
    rep2 = lint_notebooks.Report()
    lint_notebooks.lint_notebook(nb_path, rep2, allow_unexecuted=True, forbidden=[])
    assert any("table align" in e.lower() or "floating" in e.lower() for e in rep2.errors)


def test_adv_execute_notebooks_continues_to_second_cleanup_cell_when_first_cleanup_fails(tmp_path: Path) -> None:
    import execute_notebooks

    marker = tmp_path / "second_cleanup_ran.txt"
    c1 = code("raise RuntimeError('cleanup_1_exploded')")
    c1.metadata["tags"] = ["cleanup"]
    c2 = code(f"open({str(marker)!r}, 'w').write('ok')")
    c2.metadata["tags"] = ["cleanup"]
    nb_path = _write_notebook(
        tmp_path / "01_multi_cleanup.ipynb",
        [md("# Multi-cleanup"), code("raise RuntimeError('primary_boom')"), c1, c2],
    )
    res = execute_notebooks.execute_one(str(nb_path), timeout=30, fast_mode=True, threads=1, save=False)
    assert res["status"] == "failed"
    assert "primary_boom" in (res["error"] or "")
    assert marker.read_text(encoding="utf-8") == "ok"


def test_adv_py2nb_cli_main_forward_and_reverse(tmp_path: Path) -> None:
    src_py = tmp_path / "01_cli_sample.py"
    src_py.write_text(SAMPLE, encoding="utf-8")
    out_ipynb = tmp_path / "out" / "01_cli_sample.ipynb"
    assert py2nb.main([str(src_py), "-o", str(out_ipynb)]) == 0
    assert out_ipynb.is_file()

    rev_py = tmp_path / "reversed.py"
    assert py2nb.main(["--reverse", str(out_ipynb), "-o", str(rev_py)]) == 0
    assert rev_py.is_file()
    assert "# learning-meta:" in rev_py.read_text(encoding="utf-8")

    with pytest.raises(SystemExit):
        py2nb.main([str(src_py), str(src_py), "-o", str(out_ipynb)])


def test_scrub_local_paths_strips_abs_and_tilde_prefixes_across_all_output_fields(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import execute_notebooks

    fake_home = tmp_path / "home"
    fake_repo = fake_home / "workspace" / "project"
    fake_overlay = fake_home / ".sandbox" / "overlay-mount"
    fake_repo.mkdir(parents=True)
    fake_overlay.mkdir(parents=True)
    monkeypatch.setenv("HOME", str(fake_home))

    c = code("x = 1")
    c.execution_count = 7
    c.outputs = [
        nbformat.v4.new_output(
            "stream",
            name="stderr",
            text=f"{fake_repo}/learning/01_demo.py:12: UserWarning: check ~/workspace/project/data/in.csv\n",
        ),
        nbformat.v4.new_output(
            "error",
            ename="FileNotFoundError",
            evalue=f"Missing {fake_overlay}/learning/02_demo.py and ~/.sandbox/overlay-mount/cfg.yaml",
            traceback=[
                "\x1b[0;32m~/workspace/project/learning/01_demo.py\x1b[0m in <module>()",
                "\x1b[0;32m~/.sandbox/overlay-mount/learning/02_demo.py\x1b[0m in run()",
            ],
        ),
        nbformat.v4.new_output(
            "execute_result",
            execution_count=7,
            data={
                "text/plain": f"Saved to {fake_repo}/artifacts/out.png (root={fake_repo})",
                "text/html": f"<b>{fake_repo}/untouched_html</b>",
            },
        ),
    ]
    nb = nbformat.v4.new_notebook(cells=[md("# Header"), c])

    hits = execute_notebooks.scrub_local_paths(
        nb,
        repo_root=fake_repo,
        extra_prefixes=[fake_overlay],
    )
    assert hits == 8
    assert nb.cells[1].outputs[0]["text"] == "learning/01_demo.py:12: UserWarning: check data/in.csv\n"
    assert nb.cells[1].outputs[1]["evalue"] == "Missing learning/02_demo.py and cfg.yaml"
    assert nb.cells[1].outputs[1]["traceback"] == [
        "\x1b[0;32mlearning/01_demo.py\x1b[0m in <module>()",
        "\x1b[0;32mlearning/02_demo.py\x1b[0m in run()",
    ]
    assert nb.cells[1].outputs[2]["data"]["text/plain"] == "Saved to artifacts/out.png (root=.)"
    assert nb.cells[1].outputs[2]["data"]["text/html"] == f"<b>{fake_repo}/untouched_html</b>"


def test_scrub_local_paths_leaves_sources_and_execution_counts_untouched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import execute_notebooks

    fake_home = tmp_path / "home"
    fake_repo = fake_home / "workspace" / "project"
    fake_repo.mkdir(parents=True)
    monkeypatch.setenv("HOME", str(fake_home))

    md_src = f"# Notes mentioning {fake_repo}/README.md and ~/workspace/project/guide.md"
    code_src = f'p = "{fake_repo}/learning/01_a.ipynb"\nraise ValueError("boom")'
    c1 = code(code_src)
    c1.execution_count = 4
    c1.outputs = [
        nbformat.v4.new_output(
            "error",
            ename="ValueError",
            evalue="bad path ~/workspace/project/learning/01_a.ipynb",
            traceback=[f"\x1b[0;32m{fake_repo}/learning/01_a.ipynb\x1b[0m"],
        )
    ]
    c2 = code("y = 2")
    c2.execution_count = None
    nb = nbformat.v4.new_notebook(cells=[md(md_src), c1, c2])

    execute_notebooks.scrub_local_paths(nb, repo_root=fake_repo)
    assert nb.cells[0].source == md_src
    assert nb.cells[1].source == code_src
    assert nb.cells[1].execution_count == 4
    assert nb.cells[2].source == "y = 2"
    assert nb.cells[2].execution_count is None


def test_execute_notebooks_scrub_only_includes_cloud_starts_no_kernel_and_is_idempotent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import execute_notebooks

    fake_home = tmp_path / "home"
    fake_prefix = fake_home / "leaked-root"
    fake_prefix.mkdir(parents=True)
    monkeypatch.setenv("HOME", str(fake_home))

    def _forbid_kernel(*args, **kwargs):
        raise AssertionError("execute_one must not run during --scrub-only")

    monkeypatch.setattr(execute_notebooks, "execute_one", _forbid_kernel)

    folder = tmp_path / "notebooks" / "01-topic"
    folder.mkdir(parents=True)

    cpu_cell = code("1 + 1")
    cpu_cell.execution_count = 1
    cpu_cell.outputs = [nbformat.v4.new_output("stream", name="stdout", text=f"{fake_prefix}/a/b.py\n")]
    cpu_nb = _write_notebook(folder / "01_cpu.ipynb", [md("# CPU"), cpu_cell])

    cloud_cell = code("2 + 2")
    cloud_cell.execution_count = 2
    cloud_cell.outputs = [
        nbformat.v4.new_output("execute_result", execution_count=2, data={"text/plain": "~/leaked-root/c/d.sql"})
    ]
    cloud_nb = _write_notebook(
        folder / "07_scale_on_gcp_demo.ipynb",
        [md("# Cloud"), cloud_cell],
        learning={"folder": "01", "express": False, "cloud": True},
    )

    clean_cell = code("3 + 3")
    clean_cell.execution_count = 3
    clean_cell.outputs = [nbformat.v4.new_output("stream", name="stdout", text="already clean\n")]
    clean_nb = _write_notebook(folder / "02_clean.ipynb", [md("# Clean"), clean_cell])
    clean_bytes_before = clean_nb.read_bytes()

    rc1 = execute_notebooks.main(
        ["--scrub-only", "--strip-prefix", str(fake_prefix), str(tmp_path / "notebooks")]
    )
    assert rc1 == 0
    assert nbformat.read(cpu_nb, as_version=4).cells[1].outputs[0]["text"] == "a/b.py\n"
    assert nbformat.read(cloud_nb, as_version=4).cells[1].outputs[0]["data"]["text/plain"] == "c/d.sql"
    assert clean_nb.read_bytes() == clean_bytes_before

    cpu_bytes_after_first = cpu_nb.read_bytes()
    cloud_bytes_after_first = cloud_nb.read_bytes()
    mtime_ns_before = cpu_nb.stat().st_mtime_ns

    rc2 = execute_notebooks.main(
        ["--scrub-only", "--strip-prefix", str(fake_prefix), str(tmp_path / "notebooks")]
    )
    assert rc2 == 0
    assert cpu_nb.read_bytes() == cpu_bytes_after_first
    assert cloud_nb.read_bytes() == cloud_bytes_after_first
    assert cpu_nb.stat().st_mtime_ns == mtime_ns_before
