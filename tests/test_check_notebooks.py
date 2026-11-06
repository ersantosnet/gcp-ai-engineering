"""Unit tests for tools/check_notebooks.py boilerplate, badge tier, cell ID, and AST __file__ gates."""

from __future__ import annotations

import ast
import json
import urllib.parse
from pathlib import Path

import nbformat
import pytest
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

from tools import check_notebooks

AUTHOR_LINE = "**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)"
LICENSE_SOURCE = (
    "# @title Copyright & License (click to expand)\n"
    "# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)\n"
    "#\n"
    '# Licensed under the Apache License, Version 2.0 (the "License");\n'
    "#     https://www.apache.org/licenses/LICENSE-2.0"
)


def _badge_table(rel_repo_path: str, *, cloud: bool, bq: bool) -> str:
    slug = "ersantosnet/gcp-ai-engineering"
    raw = f"https://raw.githubusercontent.com/{slug}/main/{rel_repo_path}"
    enc = urllib.parse.quote(raw, safe=":")
    links = [f"https://colab.research.google.com/github/{slug}/blob/main/{rel_repo_path}"]
    if cloud:
        links.append(f"https://console.cloud.google.com/vertex-ai/colab/import/{enc}")
        links.append(f"https://console.cloud.google.com/vertex-ai/workbench/deploy-notebook?download_url={raw}")
    if bq:
        links.append(f"https://console.cloud.google.com/bigquery/import?url={raw}")
    links.append(f"https://github.com/{slug}/blob/main/{rel_repo_path}")
    tds = "\n".join(f'    <td><a href="{u}">badge</a></td>' for u in links)
    return f"<table>\n  <tr>\n{tds}\n  </tr>\n</table>"


def _write_valid_nb(
    nb_path: Path,
    rel_repo_path: str,
    *,
    cloud: bool,
    bq: bool,
    body_code: str = "x = 1 + 1\n",
) -> Path:
    nb_path.parent.mkdir(parents=True, exist_ok=True)
    nb = new_notebook()
    c0 = new_code_cell(LICENSE_SOURCE, metadata={"tags": ["license"], "cellView": "form"})
    c1 = new_markdown_cell(
        f"# Sample Lesson\n\n{_badge_table(rel_repo_path, cloud=cloud, bq=bq)}\n\n{AUTHOR_LINE}\n\nOverview text."
    )
    c2 = new_code_cell("import sys\n", metadata={"tags": ["setup"]})
    c3 = new_code_cell(body_code)
    nb.cells = [c0, c1, c2, c3]
    for i, c in enumerate(nb.cells):
        c["id"] = f"cell-{i:02d}"
    nbformat.write(nb, nb_path)
    return nb_path


@pytest.mark.parametrize(
    ("rel_path", "cloud", "bq"),
    [
        ("workshops/bigquery-ai-ml-bigframes/01_intro/lab.ipynb", True, True),
        ("workshops/bigquery-graph/01_gql/lab.ipynb", True, True),
        ("workshops/model-armor/01_templates/lab.ipynb", True, False),
        ("workshops/ai-native-harness-engineering/01_arch/lab.ipynb", True, False),
        ("workshops/machine-learning/01_pipelines/lab.ipynb", False, False),
    ],
)
def test_valid_5_4_and_2_badge_workshop_notebooks_pass(
    tmp_path: Path,
    rel_path: str,
    cloud: bool,
    bq: bool,
) -> None:
    nb_file = _write_valid_nb(tmp_path / rel_path, rel_path, cloud=cloud, bq=bq)
    assert check_notebooks.check_notebook_file(nb_file) == []


def test_cell0_license_violations_detected(tmp_path: Path) -> None:
    rel = "workshops/machine-learning/01/lab.ipynb"
    nb_file = _write_valid_nb(tmp_path / rel, rel, cloud=False, bq=False)
    raw = json.loads(nb_file.read_text(encoding="utf-8"))
    raw["cells"][0]["metadata"] = {"tags": []}
    raw["cells"][0]["source"] = ["# Wrong header\n", "x = 1\n"]
    nb_file.write_text(json.dumps(raw), encoding="utf-8")

    joined = "\n".join(check_notebooks.check_notebook_file(nb_file))
    assert "Cell 0 metadata.tags must include 'license'" in joined
    assert "Cell 0 metadata.cellView must equal 'form'" in joined
    assert "Cell 0 must start with '# @title Copyright & License (click to expand)'" in joined
    assert "Cell 0 license cell must contain only '#' comment/blank lines" in joined
    assert "Apache License, Version 2.0" in joined


def test_cell1_floating_table_wrong_tier_wrong_path_and_duplicate_author_rejected(tmp_path: Path) -> None:
    rel = "workshops/bigquery-graph/01/lab.ipynb"
    nb_file = _write_valid_nb(tmp_path / rel, "workshops/bigquery-graph/01/wrong.ipynb", cloud=True, bq=False)
    raw = json.loads(nb_file.read_text(encoding="utf-8"))
    src1 = "".join(raw["cells"][1]["source"]).replace("<table>", '<table align="left">')
    src1 = f"{src1}\n\n{AUTHOR_LINE}\n"
    raw["cells"][1]["source"] = [src1]
    nb_file.write_text(json.dumps(raw), encoding="utf-8")

    joined = "\n".join(check_notebooks.check_notebook_file(nb_file))
    assert "floating align=" in joined
    assert "Expected 5 launch badges for workshop 'bigquery-graph', got 4" in joined
    assert "missing exact View on GitHub badge URL" in joined
    assert "exactly 1" in joined


def test_cell2_setup_tag_missing_cell_id_and_dirty_outputs_detected(tmp_path: Path) -> None:
    rel = "workshops/machine-learning/01/lab.ipynb"
    nb_file = _write_valid_nb(tmp_path / rel, rel, cloud=False, bq=False)
    raw = json.loads(nb_file.read_text(encoding="utf-8"))
    raw["cells"][2]["metadata"] = {"tags": []}
    del raw["cells"][3]["id"]
    raw["cells"][3]["execution_count"] = 3
    raw["cells"][3]["outputs"] = [{"output_type": "stream", "name": "stdout", "text": ["hi\n"]}]
    nb_file.write_text(json.dumps(raw), encoding="utf-8")

    joined = "\n".join(check_notebooks.check_notebook_file(nb_file, require_clean_outputs=True))
    assert "Cell 2 metadata.tags must include 'setup'" in joined
    assert "Missing or invalid cell id in cell 3" in joined
    assert "Non-empty outputs in code cell 3" in joined
    assert "Non-null execution_count in code cell 3" in joined


def test_notebooklm_forbidden_in_workshops_and_magic_cells_handled(tmp_path: Path) -> None:
    rel = "workshops/bigquery-ai-ml-bigframes/01/lab.ipynb"
    nb_file = _write_valid_nb(
        tmp_path / rel,
        rel,
        cloud=True,
        bq=True,
        body_code="%%bigquery --project $PROJECT_ID\nSELECT 1 AS ok;\n",
    )
    assert check_notebooks.check_notebook_file(nb_file) == []

    raw = json.loads(nb_file.read_text(encoding="utf-8"))
    raw["cells"][1]["source"].append("\nGrounded in NotebookLM partition P1.\n")
    nb_file.write_text(json.dumps(raw), encoding="utf-8")
    joined = "\n".join(check_notebooks.check_notebook_file(nb_file))
    assert "NotebookLM" in joined


@pytest.mark.parametrize(
    ("snippet", "expect_violation"),
    [
        ("from pathlib import Path\np = Path(__file__).resolve()\n", True),
        ('if "__file__" not in globals():\n    p = Path(__file__)\n', True),
        ('p = Path(__file__) if "__file__" not in globals() else Path.cwd()\n', True),
        ('if "__file__" in other_mapping:\n    p = Path(__file__)\n', True),
        ('if "__file__" in globals(123):\n    p = Path(__file__)\n', True),
        ('ok = "__file__" in globals() or Path(__file__).exists()\n', True),
        ("def helper():\n    if '__file__' in locals():\n        return Path(__file__)\n", True),
        ("def helper():\n    if '__file__' in dir():\n        return Path(__file__)\n", True),
        ('if "__file__" in globals():\n    p = Path(__file__).resolve()\nelse:\n    p = Path.cwd()\n', False),
        ('if "__file__" in locals():\n    p = Path(__file__).resolve()\n', False),
        ('if "__file__" in vars():\n    p = Path(__file__).resolve()\n', False),
        ('if "__file__" in dir():\n    p = Path(__file__).resolve()\n', False),
        ('p = Path(__file__).resolve() if "__file__" in globals() else Path.cwd()\n', False),
        ('p = Path.cwd() if "__file__" not in globals() else Path(__file__).resolve()\n', False),
        ('ok = "__file__" in globals() and Path(__file__).exists()\n', False),
        ('ok = "__file__" not in globals() or Path(__file__).exists()\n', False),
        (
            'def helper():\n    if "__file__" not in globals():\n        return Path.cwd()\n    return Path(__file__)\n',
            False,
        ),
    ],
)
def test_ast_dunder_file_guard_matrix(snippet: str, expect_violation: bool) -> None:
    tree = ast.parse(snippet)
    bad_lines = check_notebooks.find_unguarded_dunder_file(tree)
    assert bool(bad_lines) is expect_violation


@pytest.mark.parametrize(
    "invalid_body",
    [
        "x = 1\nfrom __future__ import annotations\n",
        "return 1\n",
        "break\n",
        "continue\n",
        "yield 1\n",
    ],
)
def test_rejects_misplaced_future_import_and_top_level_return(
    tmp_path: Path,
    invalid_body: str,
) -> None:
    rel = "workshops/machine-learning/01_pipelines/lab.ipynb"
    nb_file = _write_valid_nb(tmp_path / rel, rel, cloud=False, bq=False, body_code=invalid_body)
    errs = check_notebooks.check_notebook_file(nb_file)
    assert any("SyntaxError in code cell 3" in e for e in errs)


def test_allows_top_level_await_in_notebook_code_cell(tmp_path: Path) -> None:
    rel = "workshops/machine-learning/01_pipelines/lab.ipynb"
    nb_file = _write_valid_nb(
        tmp_path / rel,
        rel,
        cloud=False,
        bq=False,
        body_code="import asyncio\nawait asyncio.sleep(0)\n",
    )
    assert check_notebooks.check_notebook_file(nb_file) == []


def test_allows_pre_h1_breadcrumb_and_rejects_missing_h1(tmp_path: Path) -> None:
    rel = "workshops/machine-learning/01_pipelines/lab.ipynb"
    nb_file = _write_valid_nb(tmp_path / rel, rel, cloud=False, bq=False)
    raw = json.loads(nb_file.read_text(encoding="utf-8"))
    orig_c1 = "".join(raw["cells"][1]["source"])
    raw["cells"][1]["source"] = [f"[← Back to Module](../README.md)\n\n{orig_c1}"]
    nb_file.write_text(json.dumps(raw), encoding="utf-8")
    assert check_notebooks.check_notebook_file(nb_file) == []

    raw["cells"][1]["source"] = [orig_c1.replace("# Sample Lesson", "## Subtitle Without H1", 1)]
    nb_file.write_text(json.dumps(raw), encoding="utf-8")
    errs = check_notebooks.check_notebook_file(nb_file)
    assert any("Cell 1 must contain an H1 '# ' heading" in e for e in errs)

    raw["cells"][1]["source"] = [orig_c1.replace("# Sample Lesson", "#    ", 1)]
    nb_file.write_text(json.dumps(raw), encoding="utf-8")
    blank_h1_errs = check_notebooks.check_notebook_file(nb_file)
    assert any("Cell 1 must contain an H1 '# ' heading" in e for e in blank_h1_errs)


def test_adv_cloud_badge_urls_must_match_exact_repo_and_rel_path(tmp_path: Path) -> None:
    rel_ws = "workshops/bigquery-ai-ml-bigframes/01_intro/lab.ipynb"
    nb_ws = _write_valid_nb(tmp_path / rel_ws, rel_ws, cloud=True, bq=True)
    raw = json.loads(nb_ws.read_text(encoding="utf-8"))
    wrong_raw = "https://raw.githubusercontent.com/wrong-org/wrong-repo/main/wrong.ipynb"
    wrong_enc = urllib.parse.quote(wrong_raw, safe=":")
    c1_src = "".join(raw["cells"][1]["source"])
    orig_raw = f"https://raw.githubusercontent.com/ersantosnet/gcp-ai-engineering/main/{rel_ws}"
    orig_enc = urllib.parse.quote(orig_raw, safe=":")
    c1_spoofed = (
        c1_src.replace(
            f"https://console.cloud.google.com/vertex-ai/colab/import/{orig_enc}",
            f"https://console.cloud.google.com/vertex-ai/colab/import/{wrong_enc}",
        )
        .replace(
            f"https://console.cloud.google.com/vertex-ai/workbench/deploy-notebook?download_url={orig_raw}",
            f"https://console.cloud.google.com/vertex-ai/workbench/deploy-notebook?download_url={wrong_raw}",
        )
        .replace(
            f"https://console.cloud.google.com/bigquery/import?url={orig_raw}",
            f"https://console.cloud.google.com/bigquery/import?url={wrong_raw}",
        )
    )
    raw["cells"][1]["source"] = [c1_spoofed]
    nb_ws.write_text(json.dumps(raw), encoding="utf-8")

    joined = "\n".join(check_notebooks.check_notebook_file(nb_ws))
    assert "Missing exact Open in Colab Enterprise badge URL" in joined
    assert "Missing exact Open in Vertex AI Workbench badge URL" in joined
    assert "Missing exact Open in BigQuery Studio badge URL" in joined

    # Also enforce 4-badge exact cloud URLs on learning/*scale_on_gcp*.ipynb
    rel_learn = "learning/01-exploratory-data-analysis/07_scale_on_gcp_bq.ipynb"
    nb_learn_bad = _write_valid_nb(tmp_path / rel_learn, rel_learn, cloud=False, bq=False)
    learn_errs = "\n".join(check_notebooks.check_notebook_file(nb_learn_bad, require_clean_outputs=False))
    assert "Expected 4 or 5 launch badges for learning cloud notebook" in learn_errs
    assert "Missing exact Open in Colab Enterprise badge URL" in learn_errs
    assert "Missing exact Open in Vertex AI Workbench badge URL" in learn_errs

    nb_learn_ok = _write_valid_nb(tmp_path / "ok" / rel_learn, rel_learn, cloud=True, bq=False)
    assert check_notebooks.check_notebook_file(nb_learn_ok, require_clean_outputs=False) == []


def test_adv_strip_magics_preserves_multiline_ne_and_modulo_and_handles_backslash_bang_and_time_magic(
    tmp_path: Path,
) -> None:
    rel = "workshops/machine-learning/01_pipelines/lab.ipynb"
    multiline_py = (
        "import os, sys\n"
        "if (\n"
        '    "google.colab" in sys.modules\n'
        "    and os.environ.get(\"VERTEX_PRODUCT\")\n"
        '    != "COLAB_ENTERPRISE"\n'
        "):\n"
        "    pass\n"
        "rem = (\n"
        "    100\n"
        "    % 42\n"
        ")\n"
    )
    nb_valid = _write_valid_nb(tmp_path / "valid" / rel, rel, cloud=False, bq=False, body_code=multiline_py)
    assert check_notebooks.check_notebook_file(nb_valid) == []

    bang_and_assign = (
        "%matplotlib inline\n"
        "!gcloud config set \\\n"
        "    project my-project-id\n"
        "files = !ls -la \\\n"
        "    /tmp\n"
        "assert isinstance(files, list)\n"
    )
    nb_bang = _write_valid_nb(tmp_path / "bang" / rel, rel, cloud=False, bq=False, body_code=bang_and_assign)
    assert check_notebooks.check_notebook_file(nb_bang) == []

    time_unguarded_file = "%%time\nfrom pathlib import Path\np = Path(__file__).resolve()\n"
    nb_time = _write_valid_nb(tmp_path / "time" / rel, rel, cloud=False, bq=False, body_code=time_unguarded_file)
    time_errs = check_notebooks.check_notebook_file(nb_time)
    assert any("Unguarded '__file__' reference in code cell 3 line 3" in e for e in time_errs)


def test_adv_check_notebook_file_dunder_file_nodes_dup_id_dirty_cell0_and_cli_main(tmp_path: Path) -> None:
    # 1. Decorator, default-arg, and class-base unguarded __file__ AST coverage
    for snippet in (
        "def dec(x):\n    return lambda f: f\n@dec(__file__)\ndef fn():\n    pass\n",
        "def fn(p=__file__):\n    return p\n",
        "class Base: pass\nclass Sub(Base if __file__ else object):\n    pass\n",
    ):
        assert check_notebooks.find_unguarded_dunder_file(ast.parse(snippet))

    # 2. End-to-end check_notebook_file() duplicate ID + dirty Cell 0 under --allow-outputs + unguarded __file__
    rel = "workshops/machine-learning/01_pipelines/lab.ipynb"
    nb_file = _write_valid_nb(
        tmp_path / rel,
        rel,
        cloud=False,
        bq=False,
        body_code="from pathlib import Path\np = Path(__file__)\n",
    )
    raw = json.loads(nb_file.read_text(encoding="utf-8"))
    raw["cells"][0]["execution_count"] = 1
    raw["cells"][0]["outputs"] = [{"output_type": "stream", "name": "stdout", "text": ["bad\n"]}]
    raw["cells"][3]["id"] = raw["cells"][2]["id"]
    nb_file.write_text(json.dumps(raw), encoding="utf-8")

    errs = check_notebooks.check_notebook_file(nb_file, require_clean_outputs=False)
    joined = "\n".join(errs)
    assert "Cell 0 license cell must have empty outputs" in joined
    assert "Cell 0 license cell must have execution_count=None" in joined
    assert "Duplicate cell id" in joined
    assert "Unguarded '__file__' reference in code cell 3" in joined

    # 3. CLI main() exit codes + SKIP_DIR_NAMES expansion
    clean_dir = tmp_path / "cli_clean"
    clean_nb = _write_valid_nb(clean_dir / rel, rel, cloud=False, bq=False)
    skipped_nb = clean_dir / ".ipynb_checkpoints" / "bad-checkpoint.ipynb"
    skipped_nb.parent.mkdir(parents=True, exist_ok=True)
    skipped_nb.write_text("{corrupt", encoding="utf-8")

    expanded = check_notebooks._expand_notebook_targets([str(clean_dir)])
    assert clean_nb in expanded
    assert skipped_nb not in expanded
    assert check_notebooks.main([str(clean_dir)]) == 0
    assert check_notebooks.main(["--allow-outputs", str(nb_file)]) == 1
