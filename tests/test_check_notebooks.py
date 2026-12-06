"""Unit tests for tools/check_notebooks.py boilerplate, badge tier, cell ID, and AST __file__ gates."""

from __future__ import annotations

import ast
import json
import subprocess
import urllib.parse
from pathlib import Path

import nbformat
import pytest
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

from tests.conftest import make_unittest_loader, resolve_harness_path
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
        ("workshops/apache-spark-ml/01_connect/01.1_arch/lab.ipynb", True, True),
        ("workshops/gcp-lakehouse-architecture/01_lakehouse/01.1_arch/demo.ipynb", True, True),
        ("workshops/knowledge-catalog-conversational-ai/01_catalog/01.1_core/demo.ipynb", True, True),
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


def test_grounding_tool_token_forbidden_in_workshops_and_magic_cells_handled(tmp_path: Path) -> None:
    rel = "workshops/bigquery-ai-ml-bigframes/01/lab.ipynb"
    nb_file = _write_valid_nb(
        tmp_path / rel,
        rel,
        cloud=True,
        bq=True,
        body_code="%%bigquery --project $PROJECT_ID\nSELECT 1 AS ok;\n",
    )
    assert check_notebooks.check_notebook_file(nb_file) == []

    forbidden_label = "Notebook" + "LM"
    raw = json.loads(nb_file.read_text(encoding="utf-8"))
    raw["cells"][1]["source"].append(f"\nGrounded in {forbidden_label} partition P1.\n")
    nb_file.write_text(json.dumps(raw), encoding="utf-8")
    joined = "\n".join(check_notebooks.check_notebook_file(nb_file))
    assert forbidden_label in joined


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


def test_apache_spark_ml_executed_output_hygiene_and_require_executed(tmp_path: Path) -> None:
    rel = "workshops/apache-spark-ml/01_connect/01.1_arch/lab.ipynb"

    # 1. 4-badge apache-spark-ml notebook must fail (requires 5 badges incl. BigQuery Studio)
    nb_4badge = _write_valid_nb(tmp_path / "bad4" / rel, rel, cloud=True, bq=False)
    err_4badge = "\n".join(check_notebooks.check_notebook_file(nb_4badge))
    assert "Expected 5 launch badges for workshop 'apache-spark-ml', got 4" in err_4badge
    assert "Missing exact Open in BigQuery Studio badge URL" in err_4badge

    # 2. Unexecuted 5-badge apache-spark-ml passes default check, fails --require-executed
    nb_file = _write_valid_nb(tmp_path / "spark" / rel, rel, cloud=True, bq=True)
    assert check_notebooks.check_notebook_file(nb_file, require_clean_outputs=True) == []
    req_errs = "\n".join(
        check_notebooks.check_notebook_file(nb_file, require_clean_outputs=True, require_executed_outputs=True)
    )
    assert "Expected executed outputs" in req_errs

    # 3. Valid sanitized executed output on Cell 3 passes both default and --require-executed
    safe_stream = (
        "Project: my-project-id (gcp***ml) · table: projects/lakehouse-public-data/nyc/trips · "
        "sdk: https://cloud.google.com/go/storage · workdir: /home/dataproc/work\n"
    )
    raw = json.loads(nb_file.read_text(encoding="utf-8"))
    raw["cells"][3]["execution_count"] = 1
    raw["cells"][3]["outputs"] = [{"output_type": "stream", "name": "stdout", "text": [safe_stream]}]
    nb_file.write_text(json.dumps(raw), encoding="utf-8")

    assert (
        check_notebooks.check_notebook_file(
            nb_file,
            require_clean_outputs=True,
            require_executed_outputs=True,
        )
        == []
    )
    assert check_notebooks.main([str(nb_file.parent)]) == 0
    assert check_notebooks.main(["--require-executed", str(nb_file)]) == 0

    # 4. Base64 image/png containing secret-like substrings does NOT false-positive
    fake_api_key = "AIza" + "SyDaFakeKey123456789012345"
    fake_oauth = "ya29." + "a0AfH6SMC_fake_token"
    raw["cells"][3]["outputs"].append(
        {
            "output_type": "display_data",
            "data": {
                "image/png": f"iVBORw0KGgoAAAANSUhEUgAA{fake_api_key}{fake_oauth}==",
                "text/plain": ["<Figure size 640x480 with 1 Axes>"],
            },
            "metadata": {},
        }
    )
    nb_file.write_text(json.dumps(raw), encoding="utf-8")
    assert check_notebooks.check_notebook_file(nb_file, require_clean_outputs=True, require_executed_outputs=True) == []

    # 5. Dirty Cell 0 output fails even in apache-spark-ml
    bad_c0 = json.loads(json.dumps(raw))
    bad_c0["cells"][0]["execution_count"] = 1
    bad_c0["cells"][0]["outputs"] = [{"output_type": "stream", "name": "stdout", "text": ["license\n"]}]
    nb_file.write_text(json.dumps(bad_c0), encoding="utf-8")
    c0_errs = "\n".join(check_notebooks.check_notebook_file(nb_file))
    assert "Cell 0 license cell must have empty outputs" in c0_errs
    assert "Cell 0 license cell must have execution_count=None" in c0_errs

    # 6. Untagged error output fails; tagging cell with 'expected-error' passes
    err_nb = json.loads(json.dumps(raw))
    err_nb["cells"][3]["outputs"] = [
        {
            "output_type": "error",
            "ename": "AnalysisException",
            "evalue": "Table not found",
            "traceback": ["AnalysisException: Table not found"],
        }
    ]
    nb_file.write_text(json.dumps(err_nb), encoding="utf-8")
    assert "Unhandled error output" in "\n".join(check_notebooks.check_notebook_file(nb_file))

    err_nb["cells"][3]["metadata"]["tags"] = ["expected-error"]
    nb_file.write_text(json.dumps(err_nb), encoding="utf-8")
    assert check_notebooks.check_notebook_file(nb_file, require_clean_outputs=True, require_executed_outputs=True) == []

    # 7. Every leak category in text outputs is caught
    leak_cases = [
        (fake_oauth, "Leaked OAuth/API token"),
        (fake_api_key, "Leaked OAuth/API token"),
        ("dev@" + "google.com", "Leaked email"),
        ("user@demo." + "altostrat.com", "Leaked email"),
        ("sa@prod-proj." + "iam.gserviceaccount.com", "Leaked email"),
        ("/" + "usr/local/" + "goo" + "gle/home/dev/file.py", "Leaked local home path"),
        ("/Users/" + "alice/secret.txt", "Leaked local home path"),
        ("/home/" + "alice/secret.txt", "Leaked local home path"),
        ("see go" + "/spark-internal-doc", "Internal shortlink"),
        ("gcp-ai-" + "eng-spark-ml", "Unmasked GCP project ID"),
        ("eri" + "santos-sandbox-01", "Unmasked GCP project ID"),
        ("l40" + "0-spark-lab", "Unmasked GCP project ID"),
        ("projects/real-customer-proj-99/locations/us-central1", "Unmasked GCP resource project"),
    ]
    for leaked_text, expected_msg in leak_cases:
        leaked_nb = json.loads(json.dumps(raw))
        leaked_nb["cells"][3]["outputs"] = [{"output_type": "stream", "name": "stdout", "text": [leaked_text + "\n"]}]
        nb_file.write_text(json.dumps(leaked_nb), encoding="utf-8")
        errs = "\n".join(check_notebooks.check_notebook_file(nb_file))
        assert expected_msg in errs, f"Did not catch {leaked_text!r}: got {errs!r}"


def test_system_python3_check_notebooks_stdlib_fallback(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    rel = "workshops/apache-spark-ml/01_connect/01.1_arch/lab.ipynb"
    nb_file = _write_valid_nb(tmp_path / rel, rel, cloud=True, bq=True)
    raw = json.loads(nb_file.read_text(encoding="utf-8"))
    raw["cells"][3]["execution_count"] = 1
    raw["cells"][3]["outputs"] = [{"output_type": "stream", "name": "stdout", "text": ["AUC=0.941\n"]}]
    nb_file.write_text(json.dumps(raw), encoding="utf-8")

    # 1. Simulate missing nbformat in-process
    monkeypatch.setattr(check_notebooks, "nbformat", None)
    assert check_notebooks.check_notebook_file(nb_file, require_executed_outputs=True) == []

    bad_schema = json.loads(json.dumps(raw))
    bad_schema["cells"][3]["outputs"] = [{"output_type": "bogus_type"}]
    nb_file.write_text(json.dumps(bad_schema), encoding="utf-8")
    assert any("invalid output 0 in cell 3" in e for e in check_notebooks.check_notebook_file(nb_file))

    # Restore valid notebook and invoke real /usr/bin/python3 CLI subprocess
    nb_file.write_text(json.dumps(raw), encoding="utf-8")
    res = subprocess.run(  # noqa: S603, RUF100
        [
            "/usr/bin/python3",
            str(check_notebooks.REPO_ROOT / "tools" / "check_notebooks.py"),
            "--require-executed",
            str(nb_file),
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert res.returncode == 0, f"{res.stdout}\n{res.stderr}"
    assert "OK: Verified 1 notebooks with 0 errors." in res.stdout


def test_learning_allow_outputs_skips_check9_while_non_learning_enforces_hygiene(tmp_path: Path) -> None:
    home_leak = "/" + "usr/local/" + "goo" + "gle/home/dev/model.pt"
    rel_learn = "learning/05-deep-learning/01_perceptron_to_mlp.ipynb"
    learn_nb = _write_valid_nb(tmp_path / rel_learn, rel_learn, cloud=False, bq=False)
    raw_learn = json.loads(learn_nb.read_text(encoding="utf-8"))
    raw_learn["cells"][3]["execution_count"] = 1
    raw_learn["cells"][3]["outputs"] = [{"output_type": "stream", "name": "stdout", "text": [f"Saved {home_leak}\n"]}]
    learn_nb.write_text(json.dumps(raw_learn), encoding="utf-8")

    # --allow-outputs on learning/ skips Check #9, while --require-executed still enforces Check #9
    assert check_notebooks.check_notebook_file(learn_nb, require_clean_outputs=False) == []
    assert check_notebooks.main(["--allow-outputs", str(learn_nb)]) == 0
    req_errs = "\n".join(
        check_notebooks.check_notebook_file(learn_nb, require_clean_outputs=False, require_executed_outputs=True)
    )
    assert "Leaked local home path" in req_errs

    # Standalone /tmp notebook (ws_name=None, not in learning/) with --allow-outputs MUST still run Check #9
    rel_ws = "workshops/machine-learning/01_pipelines/lab.ipynb"
    standalone_nb = _write_valid_nb(tmp_path / "standalone_lab.ipynb", rel_ws, cloud=False, bq=False)
    raw_st = json.loads(standalone_nb.read_text(encoding="utf-8"))
    raw_st["cells"][3]["execution_count"] = 1
    raw_st["cells"][3]["outputs"] = [{"output_type": "stream", "name": "stdout", "text": [f"Saved {home_leak}\n"]}]
    standalone_nb.write_text(json.dumps(raw_st), encoding="utf-8")
    assert "Leaked local home path" in "\n".join(
        check_notebooks.check_notebook_file(standalone_nb, require_clean_outputs=False)
    )


def test_long_project_ids_generic_buckets_and_rich_mime_hygiene(tmp_path: Path) -> None:
    rel = "workshops/apache-spark-ml/01_connect/01.1_arch/lab.ipynb"
    nb_file = _write_valid_nb(tmp_path / rel, rel, cloud=True, bq=True)
    fake_key = "AIza" + "SyFakeKey12345678901234567890"
    raw = json.loads(nb_file.read_text(encoding="utf-8"))
    raw["cells"][3]["execution_count"] = 1
    raw["cells"][3]["outputs"] = [
        {
            "output_type": "stream",
            "name": "stdout",
            "text": [
                "projects/biglake-public-nyc-taxi-iceberg/locations/us-central1\n",
                "projects/BIGLAKE-PUBLIC-NYC-TAXI-ICEBERG/locations/us-central1\n",
                "projects/spark***01/locations/us-central1\n",
                "gs://my-project-id-spark-staging/tmp\n",
                "gs://my-project-id-lakehouse/wh\n",
            ],
        },
        {
            "output_type": "display_data",
            "data": {
                "image/jpeg": fake_key,
                "application/pdf": fake_key,
            },
            "metadata": {},
        },
    ]
    nb_file.write_text(json.dumps(raw), encoding="utf-8")
    assert check_notebooks.check_notebook_file(nb_file, require_executed_outputs=True) == []

    mime_cases = [
        (
            {
                "application/vnd.plotly.v1+json": {
                    "title": "projects/Custom-Enterprise-Analytics-Prod-01/locations/us-central1"
                }
            },
            "projects/Custom-Enterprise-Analytics-Prod-01",
        ),
        (
            {"application/vnd.vegalite.v5+json": {"url": "gs://customer-prod-99-spark-staging/trips.parquet"}},
            "gs://customer-prod-99-spark-staging",
        ),
        (
            {"text/csv": ["uri\ngs://Tenant-Analytics-01-lakehouse/table\n"]},
            "gs://Tenant-Analytics-01-lakehouse",
        ),
        (
            {"image/svg+xml": "<svg><text>projects/real-svg-proj-01/datasets/d</text></svg>"},
            "projects/real-svg-proj-01",
        ),
    ]
    for data_payload, expected_sub in mime_cases:
        bad = json.loads(json.dumps(raw))
        bad["cells"][3]["outputs"] = [{"output_type": "display_data", "data": data_payload, "metadata": {}}]
        nb_file.write_text(json.dumps(bad), encoding="utf-8")
        errs = "\n".join(check_notebooks.check_notebook_file(nb_file))
        assert expected_sub in errs, f"Expected {expected_sub!r} in {errs!r}"


def test_ansi_sgr_osc_json_array_and_billing_account_hygiene(tmp_path: Path) -> None:
    rel = "workshops/apache-spark-ml/01_connect/01.1_arch/lab.ipynb"
    nb_file = _write_valid_nb(tmp_path / rel, rel, cloud=True, bq=True)
    gkey_prefix = "AI" + "za"
    oauth_prefix = "ya" + "29."
    fake_gkey = gkey_prefix + "SyFakeKey12345678901234567890"
    short_gkey_tail = "SySixteenCharKey"
    fake_oauth_tail = "a0AfH6SMFakeAccess999"
    fake_oauth = oauth_prefix + fake_oauth_tail
    blocked_live = "gcp-ai-" + "eng-spark-ml"
    prohib_tool = "Notebook" + "LM"
    raw = json.loads(nb_file.read_text(encoding="utf-8"))
    raw["cells"][3]["metadata"] = {"tags": ["expected-error"]}
    raw["cells"][3]["execution_count"] = 1

    # 1. Allowlisted outputs: placeholders, UUIDs, lowercase hex batch IDs, pure-letter words,
    #    ANSI-adjacent public catalogs, binary uppercase MIMEs, and JSON/Plotly string arrays
    raw["cells"][3]["outputs"] = [
        {
            "output_type": "stream",
            "name": "stdout",
            "text": [
                "Billing masked: billingAccounts/000000-000000-000000 and 000000-000000-000000\n",
                "Billing sample: billingAccounts/012345-6789ab-cdef01 and billingAccounts/my-billing-account\n",
                "Billing preview: billingAccounts/01***AB\n",
                "Run UUIDs: 550e8400-e29b-41d4-a716-446655440000 and 550E8400-E29B-41D4-A716-446655440000\n",
                "Batch ID: spark-abcdef-261107-a1b2c3\n",
                "Words: COFFEE-FACADE-DECADE\n",
                "URL path: https://storage.googleapis.com/go/lang-sdk and s3://bucket/go/pkg\n",
                "ANSI boundary: projects/biglake-public-nyc-taxi-iceberg\x1b[0mGentoo\n",
            ],
        },
        {
            "output_type": "display_data",
            "data": {
                "IMAGE/PNG": fake_gkey,
                "APPLICATION/PDF": fake_oauth,
                "application/octet-stream": fake_gkey,
                "application/json": ["projects/biglake-public-nyc-taxi-iceberg", "Gentoo"],
                "application/vnd.plotly.v1+json": {
                    "data": [{"x": ["Warehouse: ", "projects/biglake-public-nyc-taxi-iceberg", "Gentoo"]}]
                },
            },
            "metadata": {},
        },
    ]
    nb_file.write_text(json.dumps(raw), encoding="utf-8")
    assert check_notebooks.check_notebook_file(nb_file, require_executed_outputs=True) == []

    # 2. Rejected outputs: ANSI SGR/OSC wrappers, mid-token ANSI splits, JSON array & Plotly leaks, and billing IDs
    leak_outputs = [
        (
            {
                "output_type": "error",
                "ename": "RuntimeError",
                "evalue": "boom",
                "traceback": [
                    "\x1b[0;31m---\x1b[0m",
                    "\x1b[0;31mprojects/cust-tenant-prod-01/locations/us-central1\x1b[0m",
                ],
            },
            "projects/cust-tenant-prod-01",
        ),
        (
            {
                "output_type": "error",
                "ename": "RuntimeError",
                "evalue": "string-traceback",
                "traceback": "Error\x1b[0mprojects/cust-tenant-prod-02/locations/us-central1",
            },
            "projects/cust-tenant-prod-02",
        ),
        (
            {
                "output_type": "stream",
                "name": "stderr",
                "text": [f"\x1b[31m{fake_oauth}\x1b[0m\n"],
            },
            "Leaked OAuth/API token",
        ),
        (
            {
                "output_type": "stream",
                "name": "stderr",
                "text": [f"\x1b]8;;https://example.com\x07{fake_gkey}\x1b]8;;\x07\n"],
            },
            "Leaked OAuth/API token",
        ),
        (
            {
                "output_type": "stream",
                "name": "stderr",
                "text": ["\x1b]0;spark-job\x1b\\projects/osc-st-proj-01/locations/us-central1\n"],
            },
            "projects/osc-st-proj-01",
        ),
        (
            {
                "output_type": "stream",
                "name": "stderr",
                "text": [f"{oauth_prefix}\x1b[31m{fake_oauth_tail}\x1b[0m\n"],
            },
            "Leaked OAuth/API token",
        ),
        (
            {
                "output_type": "stream",
                "name": "stderr",
                "text": [f"{gkey_prefix}\x1b[31m{short_gkey_tail}\x1b[0m\n"],
            },
            "Leaked OAuth/API token",
        ),
        (
            {
                "output_type": "stream",
                "name": "stderr",
                "text": [f"\x1b[1;31m{blocked_live}\x1b[0m\n"],
            },
            blocked_live,
        ),
        (
            {
                "output_type": "stream",
                "name": "stderr",
                "text": ["gcp-" + "ai-\x1b[31m" + "eng-" + "spark-ml\x1b[0m\n"],
            },
            blocked_live,
        ),
        (
            {
                "output_type": "stream",
                "name": "stderr",
                "text": ["alice@\x1b[31m" + "google.com\x1b[0m\n"],
            },
            "Leaked email",
        ),
        (
            {
                "output_type": "stream",
                "name": "stderr",
                "text": ["file:\x1b[31m" + "///" + "tmp/local.parquet\x1b[0m\n"],
            },
            "Leaked local file URI",
        ),
        (
            {
                "output_type": "stream",
                "name": "stderr",
                "text": ["Note\x1b[0mbook" + "LM grounding leak\n"],
            },
            prohib_tool,
        ),
        (
            {
                "output_type": "stream",
                "name": "stderr",
                "text": ["\x1b[32m/" + "Users/alice/nb.py\x1b[0m\n"],
            },
            "Leaked local home path",
        ),
        (
            {
                "output_type": "display_data",
                "data": {
                    "application/json": ["Adelie", "projects/cust-tenant-prod-01"],
                },
                "metadata": {},
            },
            "projects/cust-tenant-prod-01",
        ),
        (
            {
                "output_type": "display_data",
                "data": {
                    "application/vnd.plotly.v1+json": {
                        "title": "\x1b[0;31mprojects/cust-tenant-prod-01\x1b[0m"
                    },
                },
                "metadata": {},
            },
            "projects/cust-tenant-prod-01",
        ),
        (
            {
                "output_type": "stream",
                "name": "stdout",
                "text": ["Account: billingAccounts/01ABCD-23EF45-6789AB\n"],
            },
            "billingAccounts/01ABCD-23EF45-6789AB",
        ),
        (
            {
                "output_type": "stream",
                "name": "stdout",
                "text": ["\x1b[0;33m01ABCD-23EF45-6789AB\x1b[0m\n"],
            },
            "01ABCD-23EF45-6789AB",
        ),
        (
            {
                "output_type": "stream",
                "name": "stdout",
                "text": ["cluster-01ABCD-23EF45-6789AB and Error_01ABCD-23EF45-6789AB\n"],
            },
            "01ABCD-23EF45-6789AB",
        ),
    ]
    for out_obj, expected_msg in leak_outputs:
        bad = json.loads(json.dumps(raw))
        bad["cells"][3]["outputs"] = [out_obj]
        nb_file.write_text(json.dumps(bad), encoding="utf-8")
        errs = "\n".join(check_notebooks.check_notebook_file(nb_file))
        assert expected_msg in errs, f"Expected {expected_msg!r} in {errs!r}"


def test_underscore_boundaries_multiline_json_file_uri_and_prohibited_tool_outputs(tmp_path: Path) -> None:
    rel = "workshops/apache-spark-ml/01_connect/01.1_arch/lab.ipynb"
    nb_file = _write_valid_nb(tmp_path / rel, rel, cloud=True, bq=True)
    raw = json.loads(nb_file.read_text(encoding="utf-8"))
    raw["cells"][3]["execution_count"] = 1

    blocked_l400 = "l40" + "0-spark-01"
    blocked_eri = "eri" + "santos-dev-01"
    blocked_eng_var = "gcp-ai-" + "eng-custom-99"
    dot_oauth = "ya" + "29." + "c.b0ImpersonatedPayload99"
    short_gkey = "AI" + "za" + "SySixteenCharKey"
    local_file_uri = "file:" + "///" + "workspace/notebook.py"
    prohib_tool = "Notebook" + "LM"

    # 1. Multiline \n and \t leaks inside application/vnd.plotly.v1+json (must NOT be masked by json.dumps escapes)
    plotly_multiline = json.loads(json.dumps(raw))
    plotly_multiline["cells"][3]["outputs"] = [
        {
            "output_type": "display_data",
            "data": {
                "application/vnd.plotly.v1+json": {
                    "header\nprojects/cust-plotly-nl-01/locations/us-central1": "val",
                    "trace": "row\n/" + "Users/alice/plot.py",
                    "bucket": "col\tgs://customer-prod-99-lakehouse/silver",
                    "proj": f"id\n{blocked_l400}",
                    "doc": "ref\tgo" + "/InternalSparkDoc",
                }
            },
            "metadata": {},
        }
    ]
    nb_file.write_text(json.dumps(plotly_multiline), encoding="utf-8")
    plotly_errs = "\n".join(check_notebooks.check_notebook_file(nb_file))
    for expected in (
        "projects/cust-plotly-nl-01",
        "Leaked local home path",
        "gs://customer-prod-99-lakehouse",
        blocked_l400,
        "Internal shortlink",
    ):
        assert expected in plotly_errs, f"Missing {expected!r} in {plotly_errs!r}"

    # 2. Underscore-prefixed leaks, expanded corp/SA emails, https://go/, file: URIs, and prohibited tool name
    stream_cases = [
        (f"Error_{dot_oauth}", "Leaked OAuth/API token"),
        (f"Error_{short_gkey}", "Leaked OAuth/API token"),
        (f"Error_{blocked_l400}", blocked_l400),
        (f"bkt-{blocked_eri}-lakehouse", blocked_eri),
        (f"dataproc-{blocked_eng_var}", blocked_eng_var),
        ("Error_projects/cust-underscore-01/locations/us-central1", "projects/cust-underscore-01"),
        ("Error_gs://cust-underscore-01-spark-staging/job.py", "gs://cust-underscore-01-spark-staging"),
        ("Docs at https://go" + "/spark-internal-runbook", "Internal shortlink"),
        ("owner=alice@" + "googlers.com", "Leaked email"),
        ("owner=alice@corp." + "google.com", "Leaked email"),
        ("err_alice@" + "google.com_end", "Leaked email"),
        ("sa=123456789-compute@" + "developer.gserviceaccount.com", "Leaked email"),
        ("sa=my-app@" + "appspot.gserviceaccount.com", "Leaked email"),
        ("sa=123456789@" + "cloudservices.gserviceaccount.com", "Leaked email"),
        ("sa=123456789@" + "cloudbuild.gserviceaccount.com", "Leaked email"),
        (f"Loaded {local_file_uri}", "Leaked local file URI"),
        ("\x1b[32mfile:" + "///" + "tmp/local.parquet\x1b[0m", "Leaked local file URI"),
        (f"Source: {prohib_tool} partition", prohib_tool),
    ]
    for sample_line, expected_sub in stream_cases:
        bad = json.loads(json.dumps(raw))
        bad["cells"][3]["outputs"] = [{"output_type": "stream", "name": "stdout", "text": [sample_line + "\n"]}]
        nb_file.write_text(json.dumps(bad), encoding="utf-8")
        errs = "\n".join(check_notebooks.check_notebook_file(nb_file))
        assert expected_sub in errs, f"Did not flag {sample_line!r}: got {errs!r}"


def test_colon_sgr_osc8_segment_windows_metadata_and_markdown_hygiene(tmp_path: Path) -> None:
    rel = "workshops/apache-spark-ml/01_connect/01.1_arch/lab.ipynb"
    nb_file = _write_valid_nb(tmp_path / rel, rel, cloud=True, bq=True)
    raw = json.loads(nb_file.read_text(encoding="utf-8"))
    raw["cells"][3]["metadata"] = {"tags": ["expected-error"]}
    raw["cells"][3]["execution_count"] = 1

    oauth_tok = "ya" + "29." + "a0AfH6SMBxSecretToken98765"
    api_key = "AI" + "za" + "SyAbCdEfGhIjKlMnOpQrStUvWxYz12"
    g_dom = "goo" + "gle.com"
    gs_dom = "goo" + "glers.com"
    home_prefix = "/" + "usr/local/"
    home_tail = "goo" + "gle/home/" + "eri" + "santos/secret.py"
    bare_home = "/" + "usr/local/" + "goo" + "gle/home"
    blocked_proj = "gcp-ai-" + "eng-spark-ml"
    bill_id = "01ABCD-" + "23EF45-6789AB"
    file_scheme = "file:" + "//"
    prohib_tool = "Notebook" + "LM"

    # 1. Allowlisted ANSI/OSC/Markdown boundaries, safe placeholder emails, and macOS/repo slugs must produce 0 false positives
    allow_nb = json.loads(json.dumps(raw))
    allow_nb["cells"][3]["outputs"] = [
        {
            "output_type": "stream",
            "name": "stdout",
            "text": [
                "\x1b[36mprojects/biglake-public-nyc-taxi-iceberg\x1b[0mGentoo\n",
                "\x1b[1mprojects/bigquery-public-data\x1b[0m-extra\n",
                "Placeholders: projects/my-demo-gcp-project and projects/enterprise-mlops-prod\n",
                "\x1b]8;;https://cloud.example.com\x1b\\projects/biglake-public-nyc-taxi-iceberg\x1b]8;;\x1b\\Gentoo\n",
                "\x1b[36mgs://my-project-id-lakehouse\x1b[0m-spark-staging\n",
                "\x1b[36m000000-000000-000000\x1b[0m-23EF45\n",
                "\x1b[32m/home/dataproc\x1b[0mJobs and \x1b[32m/Users/your-user\x1b[0mWork\n",
                "SA: spark-workload-sa@my-project-id.iam.gserviceaccount.com and 000000000000-compute@developer.gserviceaccount.com\n",
                "\x1b[36mspark-workload-sa@my-project-id.iam.gserviceaccount.com\x1b[0mDone\n",
                "Repo: gcp-ai-engineering and gcp-ai-engineering-demo\n",
                "Masked: projects/spark-ml***01 and **projects/biglake-public-nyc-taxi-iceberg**\n",
            ],
        }
    ]
    nb_file.write_text(json.dumps(allow_nb), encoding="utf-8")
    assert check_notebooks.check_notebook_file(nb_file, require_executed_outputs=True) == []
    assert check_notebooks.check_executed_output_hygiene(nb_file, allow_nb["cells"]) == []
    assert check_notebooks.check_executed_output_hygiene(nb_file, allow_nb["cells"], allow_nb["metadata"]) == []

    # 2. Colon SGR, OSC-8 URLs, contiguous 2..6 segment windows across all 12 checks, and Markdown bold projects
    six_seg_oauth = (
        "\x1b[31mya\x1b[32m29\x1b[33m.\x1b[34ma0Af\x1b[35mH6SM\x1b[36mBxSecretToken98765\x1b[0m"
    )
    six_seg_oauth_prefixed = (
        "Error\x1b[0mya\x1b[32m29\x1b[33m.\x1b[34ma0Af\x1b[35mH6SM\x1b[36mBxSecretToken98765\x1b[0m"
    )
    adv_vectors = [
        (f"\x1b[38:5:196m{oauth_tok}\x1b[0m", "Leaked OAuth/API token"),
        (six_seg_oauth, "Leaked OAuth/API token"),
        (six_seg_oauth_prefixed, "Leaked OAuth/API token"),
        (f"\x1b[38:2:255:0:0m{blocked_proj}\x1b[0m", blocked_proj),
        ("\x1b[38:2:255:0:0m" + "projects" + "/secret-customer-proj\x1b[0m", "projects/secret-customer-proj"),
        (
            f"\x1b]8;id=99;{file_scheme}{home_prefix}{home_tail}\x1b\\secret.py:42\x1b]8;;\x1b\\",
            "Leaked local home path",
        ),
        (
            f"\x1b]8;;https://console.cloud.example.com/dataproc?project={blocked_proj}\x1b\\Batch\x1b]8;;\x1b\\",
            blocked_proj,
        ),
        (f"Error\x1b[0mya29.\x1b[31m{oauth_tok[5:]}\x1b[0m", "Leaked OAuth/API token"),
        (f"Error\x1b[0mAIza\x1b[31m{api_key[4:]}\x1b[0m", "Leaked OAuth/API token"),
        (f"\x1b[31malice@\x1b[0m{g_dom}\x1b[32mFailed\x1b[0m", "Leaked email"),
        (
            f"spark-workload-sa@my-project-id.iam.gserviceaccount.com and real@{g_dom}",
            f"real@{g_dom}",
        ),
        (f"\x1b[31m{home_prefix}\x1b[0m{home_tail}", "Leaked local home path"),
        (f"Dir: {bare_home}", "Leaked local home path"),
        (f"host=dev-vm.\x1b[31mc.{gs_dom}\x1b[0m", "Leaked local home path"),
        ("\x1b[31mgo/\x1b[0mspark-internal-design", "Internal shortlink"),
        (f"Error\x1b[0m{blocked_proj[:7]}\x1b[31m{blocked_proj[7:]}\x1b[0m", blocked_proj),
        ("\x1b[36m" + "projects" + "/\x1b[0msecret-customer-proj", "projects/secret-customer-proj"),
        ("gs://" + "\x1b[33mcustomer-prod-99\x1b[0m-lakehouse", "gs://customer-prod-99-lakehouse"),
        ("billingAccounts/\x1b[31m" + bill_id + "\x1b[0m", "billingAccounts/" + bill_id),
        ("\x1b[31m01ABCD-\x1b[0m23EF45-6789AB", bill_id),
        (f"Error\x1b[0m{file_scheme}\x1b[31m/tmp/spark-warehouse\x1b[0m", "Leaked local file URI"),
        ("Note\x1b[0mbook" + "LM", prohib_tool),
        ("Connected to **" + "projects" + "/secret-customer-proj**", "projects/secret-customer-proj"),
    ]
    for sample_line, expected_sub in adv_vectors:
        bad = json.loads(json.dumps(raw))
        bad["cells"][3]["outputs"] = [{"output_type": "stream", "name": "stdout", "text": [sample_line + "\n"]}]
        errs = check_notebooks.check_executed_output_hygiene(nb_file, bad["cells"])
        assert len(errs) == len(set(errs)), f"Duplicate errors emitted: {errs}"
        joined = "\n".join(errs)
        assert expected_sub in joined, f"Did not catch {sample_line!r}: got {joined!r}"

    # 3. Output MIME keys, output metadata, cell metadata (code + markdown), and notebook-level metadata scanning
    mime_key_nb = json.loads(json.dumps(raw))
    mime_key_nb["cells"][3]["outputs"] = [
        {
            "output_type": "display_data",
            "data": {f"application/vnd.{blocked_proj}+json": {"ok": 1}},
            "metadata": {},
        }
    ]
    nb_file.write_text(json.dumps(mime_key_nb), encoding="utf-8")
    assert blocked_proj in "\n".join(check_notebooks.check_notebook_file(nb_file))

    out_meta_nb = json.loads(json.dumps(raw))
    out_meta_nb["cells"][3]["outputs"] = [
        {
            "output_type": "display_data",
            "data": {"image/png": "AAAA"},
            "metadata": {"origin": blocked_proj},
        }
    ]
    nb_file.write_text(json.dumps(out_meta_nb), encoding="utf-8")
    assert blocked_proj in "\n".join(check_notebooks.check_notebook_file(nb_file))

    cell_meta_nb = json.loads(json.dumps(raw))
    cell_meta_nb["cells"][1]["metadata"] = {"papermill": {"path": home_prefix + home_tail}}
    cell_meta_nb["cells"][3]["outputs"] = [{"output_type": "stream", "name": "stdout", "text": ["ok\n"]}]
    nb_file.write_text(json.dumps(cell_meta_nb), encoding="utf-8")
    assert "metadata of cell 1" in "\n".join(check_notebooks.check_notebook_file(nb_file))

    nb_meta_nb = json.loads(json.dumps(raw))
    nb_meta_nb["metadata"]["papermill"] = {"input_path": home_prefix + home_tail, "proj": blocked_proj}
    nb_meta_nb["cells"][3]["outputs"] = [{"output_type": "stream", "name": "stdout", "text": ["ok\n"]}]
    nb_file.write_text(json.dumps(nb_meta_nb), encoding="utf-8")
    nb_meta_errs = "\n".join(check_notebooks.check_notebook_file(nb_file))
    assert "notebook metadata" in nb_meta_errs
    assert blocked_proj in nb_meta_errs


def test_span_projection_multisegment_allowlist_and_template_emails(tmp_path: Path) -> None:
    rel = "workshops/apache-spark-ml/01_connect/01.1_arch/lab.ipynb"
    nb_file = _write_valid_nb(tmp_path / rel, rel, cloud=True, bq=True)
    raw = json.loads(nb_file.read_text(encoding="utf-8"))
    raw["cells"][3]["metadata"] = {"tags": ["expected-error"]}
    raw["cells"][3]["execution_count"] = 1

    rainbow_bq = (
        "".join(f"\x1b[{31 + (i % 6)}m{ch}" for i, ch in enumerate("projects/bigquery-public-data"))
        + "\x1b[0m\n"
    )
    clean_nb = json.loads(json.dumps(raw))
    clean_nb["cells"][3]["outputs"] = [
        {
            "output_type": "stream",
            "name": "stdout",
            "text": [
                "\x1b[32mprojects/bigq\x1b[36muery\x1b[35m-public-data\x1b[0m\n",
                rainbow_bq,
                "\x1b[32mprojects/bigquery\x1b[0m-public-data\n",
                "\x1b[36mprojects/biglake-public-nyc-taxi-iceberg\x1b[32mGentoo\x1b[0m\n",
                "\x1b[38;2;255;0;0mprojects/cloud-samples-data\x1b[38;5;0m/spark\x1b[0m\n",
                "\x1b[32mgs://biglake-public-\x1b[36mnyc-taxi-iceberg-\x1b[35mlakehouse\x1b[0m/t\n",
                "gs://spark***-lakehouse/silver and projects/spark***01\n",
                "billingAccounts/01ABCD***89 and \x1b[32mbillingAccounts/01ABCD\x1b[36m***89\x1b[0m\n",
                "\x1b[31m{proj_number}-comp\x1b[32m" + "ute@developer.gserviceaccount.com\x1b[0m\n",
                "service-\x1b[31m{proj_number}\x1b[32m@gcp-sa-dataproc.iam.gserviceaccount.com\n",
                "{sa_name}@my-project-id.iam.gserviceaccount.com\n",
                "Error\x1b[32m000000000000-compute@developer.gserviceaccount.com\x1b[0m\n",
                "\x1b[34mhttps://cloud.google.com/\x1b[36mgo/storage\x1b[0m\n",
                "/Users/username/" + "home/my_spark_app/main.py\n",
            ],
        }
    ]
    assert check_notebooks.check_executed_output_hygiene(nb_file, clean_nb["cells"], clean_nb["metadata"]) == []

    blocked_proj = "gcp-ai-" + "eng-spark-ml"
    bill_id = "01ABCD-" + "23EF45-6789AB"
    bare_home = "/" + "usr/local/" + "goo" + "gle/home"
    oauth_raw = "ya" + "29.a0AfH6SMBxRainbowToken12345"
    rainbow_oauth = (
        "".join(f"\x1b[{31 + (i % 6)}m{ch}" for i, ch in enumerate(oauth_raw)) + "\x1b[0m"
    )
    dirty_lines = [
        (rainbow_oauth, "Leaked OAuth/API token"),
        ("Error\x1b[0malice@" + "goo" + "gle.com", "Leaked email 'alice@"),
        (f"{{sa_name}}@{blocked_proj}.iam.gserviceaccount.com", "Leaked email"),
        ("{sa_name}@real-customer-prod.iam.gserviceaccount.com", "Leaked email"),
        (f"{oauth_raw}{{proj_number}}-compute@developer.gserviceaccount.com", "Leaked OAuth/API token"),
        ("gs://\x1b[31mgcp-ai-" + "eng-spark\x1b[0m-ml-spark-staging/jobs/1.py", "gs://"),
        (f"\x1b[31m{bare_home}\x1b[0m/alice", "Leaked local home path"),
        (bare_home, "Leaked local home path"),
        ("\x1b[31mfile:" + "///file:\x1b[0m///tmp/w", "Leaked local file URI"),
        ("**" + "projects" + "/secret-bold-01**", "projects/secret-bold-01"),
        ("**alice@" + "goo" + "gle.com**", "Leaked email 'alice@"),
        (f"**billingAccounts/{bill_id}**", f"billingAccounts/{bill_id}"),
    ]
    for line, expected in dirty_lines:
        bad = json.loads(json.dumps(raw))
        bad["cells"][3]["outputs"] = [{"output_type": "stream", "name": "stdout", "text": [line + "\n"]}]
        errs = "\n".join(check_notebooks.check_executed_output_hygiene(nb_file, bad["cells"], {}))
        assert expected in errs, f"Missed {line!r}: {errs!r}"


def test_ipynb_channel_parity_cell_id_attachments_and_mime_params(tmp_path: Path) -> None:
    rel = "workshops/apache-spark-ml/01_connect/01.1_arch/lab.ipynb"
    nb_file = _write_valid_nb(tmp_path / rel, rel, cloud=True, bq=True)
    raw = json.loads(nb_file.read_text(encoding="utf-8"))
    raw["cells"][3]["execution_count"] = 1

    blocked_proj = "gcp-ai-" + "eng-spark-ml"
    fake_gkey = "AI" + "za" + "SyFakeBinaryBase64Payload123456"

    id_nb = json.loads(json.dumps(raw))
    id_nb["cells"][1]["id"] = f"cell-{blocked_proj}"
    id_errs = "\n".join(check_notebooks.check_executed_output_hygiene(nb_file, id_nb["cells"], {}))
    assert "id of cell 1" in id_errs and blocked_proj in id_errs

    att_nb = json.loads(json.dumps(raw))
    att_nb["cells"][1]["attachments"] = {
        "diagram.svg": {
            "image/svg+xml;charset=utf-8": [f"<svg>{blocked_proj}</svg>"],
            "image/png;charset=binary": fake_gkey,
        }
    }
    att_errs = "\n".join(check_notebooks.check_executed_output_hygiene(nb_file, att_nb["cells"], {}))
    assert "attachments of cell 1" in att_errs and blocked_proj in att_errs
    assert "Leaked OAuth/API token" not in att_errs

    png_key_nb = json.loads(json.dumps(raw))
    png_key_nb["cells"][3]["outputs"] = [
        {
            "output_type": "display_data",
            "metadata": {},
            "data": {f"image/png;p={blocked_proj}": fake_gkey},
        }
    ]
    png_key_errs = "\n".join(check_notebooks.check_executed_output_hygiene(nb_file, png_key_nb["cells"], {}))
    assert blocked_proj in png_key_errs
    assert "Leaked OAuth/API token" not in png_key_errs

    svg_json_nb = json.loads(json.dumps(raw))
    svg_json_nb["cells"][3]["outputs"] = [
        {
            "output_type": "display_data",
            "metadata": {},
            "data": {
                "IMAGE/SVG+XML; charset=utf-8": ["<svg>projects/cust-svg-param-01</svg>"],
                "application/vnd.foo+json;charset=utf-8": {"proj": "projects/cust-json-param-02"},
            },
        }
    ]
    svg_json_errs = "\n".join(check_notebooks.check_executed_output_hygiene(nb_file, svg_json_nb["cells"], {}))
    assert "projects/cust-svg-param-01" in svg_json_errs
    assert "projects/cust-json-param-02" in svg_json_errs


@pytest.mark.parametrize(
    "clean_line",
    [
        "<proj_number>-compute@developer.gserviceaccount.com",
        "{proj_number}-compute@developer.gserviceaccount.com",
        "<project>-compute@developer.gserviceaccount.com",
        "service-<project_number>@gcp-sa-dataproc.iam.gserviceaccount.com",
        "<td><proj_number>-compute@developer.gserviceaccount.com</td>",
        "<sa_name>@<project_id>.iam.gserviceaccount.com",
        "{sa_name}@example-project-id.iam.gserviceaccount.com",
        "{sa_name}-worker@my-project-id.iam.gserviceaccount.com",
        "<env>-spark-sa@my-project-id.iam.gserviceaccount.com",
        "***@proj-***.iam.gserviceaccount.com",
        "***@" + "goo" + "gle.com",
        "al***ce@" + "goo" + "gle.com",
        "**al***ce@" + "goo" + "gle.com**",
        "***al***ce@" + "goo" + "gle.com***",
        "****al***ce@" + "goo" + "gle.com****",
        "<svg>***@" + "goo" + "gle.com</svg>",
        "contact@" + "goo" + "gle.company",
        "projects/my-project-id/locations/us-central1",
        "projects/my-project-idprojects/my-project-id",
        "projects/biglake-public-nyc-taxi-icebergsc://127.0.0.1:15002",
        "projects/biglake-public-nyc-taxi-icebergs3://bucket/key",
        "projects/my-project-idsc://remote:15002",
        "projects/my-project-ids3://bucket/key",
        "al***ce@" + "goo" + "gle.comsc://remote:15002",
        "al***ce@" + "goo" + "gle.coms3://bucket/key",
        "<project>-compute@developer.gserviceaccount.com" + (" " * 600) + "<project>demo</project>",
        "billingAccounts/000000-000000-000000000000-000000-000000",
        "*al***ce@" + "goo" + "gle.com*",
        "**Owner**al***ce@" + "goo" + "gle.com",
        "***Owner***al***ce@" + "goo" + "gle.com",
        "projects/my-project-idgithub_pat_1234567890",
        "billingAccounts/012345-6789AB-CDEF01github_pat_1234567890",
        "projects/my-project-idbq://proj.ds.tbl",
        "organizations/000000000000billingAccounts/012345-6789AB-CDEF01",
        "<email>al***ce@" + "goo" + "gle.com",
        "<user>al***ce@" + "goo" + "gle.com",
    ],
)
def test_canonical_email_and_resource_clean_allowlist(tmp_path: Path, clean_line: str) -> None:
    rel = "workshops/apache-spark-ml/01_connect/01.1_arch/lab.ipynb"
    nb_file = _write_valid_nb(tmp_path / rel, rel, cloud=True, bq=True)
    raw = json.loads(nb_file.read_text(encoding="utf-8"))
    raw["cells"][3]["execution_count"] = 1
    raw["cells"][3]["outputs"] = [{"output_type": "stream", "name": "stdout", "text": [clean_line + "\n"]}]
    assert check_notebooks.check_executed_output_hygiene(nb_file, raw["cells"], {}) == []


@pytest.mark.parametrize(
    ("dirty_line", "expected"),
    [
        ("<td>alice@" + "goo" + "gle.com</td>", "alice@"),
        ("<td>987654321098-compute@developer.gserviceaccount.com</td>", "987654321098-compute@"),
        ("<div>987654321098-compute@developer.gserviceaccount.com</div>", "987654321098-compute@"),
        ("<code>987654321098-compute@developer.gserviceaccount.com</code>", "987654321098-compute@"),
        ("<my-cell>987654321098-compute@developer.gserviceaccount.com</my-cell>", "987654321098-compute@"),
        ("<col-val>987654321098-compute@developer.gserviceaccount.com</col-val>", "987654321098-compute@"),
        ("<proj_number>987654321098-compute@developer.gserviceaccount.com</proj_number>", "987654321098-compute@"),
        ("<svg>***alice.smith@" + "goo" + "gle.com***</svg>", "alice.smith@"),
        ("***alice.smith@" + "goo" + "gle.com***", "alice.smith@"),
        ("foo***alice.smith@" + "goo" + "gle.com***", "alice.smith@"),
        ("***foo***alice.smith@" + "goo" + "gle.com******", "alice.smith@"),
        ("***Owner***alice.smith@" + "goo" + "gle.com", "alice.smith@"),
        ("***@real-customer-prod-01.iam.gserviceaccount.com", "Leaked email"),
        ("{sa_name}@real-customer-prod-01.iam.gserviceaccount.com", "Leaked email"),
        ("<sa_name>@real-customer-prod-01.iam.gserviceaccount.com", "Leaked email"),
        ("{user}@" + "goo" + "gle.com", "Leaked email"),
        ("{proj_number}-" + "ya" + "29.a0AfH6SMBxSample123456@developer.gserviceaccount.com", "Leaked email"),
        ("{proj_number}-" + "l40" + "0-agentic-ds-01@developer.gserviceaccount.com", "Leaked email"),
        ("987654321098123456-{proj_number}@developer.gserviceaccount.com", "Leaked email"),
        ("ya" + "29.a0AfH6SMBxSample123456@my-project-id.iam.gserviceaccount.com", "Leaked email"),
        ("***@" + "l40" + "0-agentic-ds-01.iam.gserviceaccount.com", "Leaked email"),
        (
            "\x1b[31malice@" + "goo" + "gle.com\x1b[0m{proj_number}@developer.gserviceaccount.com",
            "Leaked email 'alice@",
        ),
        ("***projects/secret-customer-proj***Word", "projects/secret-customer-proj"),
        ("Proj: " + "gcp-ai-" + "en\x1b]8;;\x1b\\g-spark-ml", "Unmasked GCP project ID"),
        (
            "gs://cust-lake-proj-lakehousegs://cust-lake-proj-lakehouse",
            "gs://cust-lake-proj-lakehouse",
        ),
        (
            "gs://secret-proj-01-lakehouse/a.parquetgs://secret-proj-02-lakehouse/b.parquet",
            "gs://secret-proj-02-lakehouse",
        ),
        ("projects/cust-prod-01projects/cust-prod-02", "projects/cust-prod-01"),
        ("projects/acmeprojects/locations/us-central1", "projects/acmeprojects"),
        ("projects/acme-cloud-projects/locations/us-central1", "projects/acme-cloud-projects"),
        ("alice.smith@" + "goo" + "gle.comalice.smith@" + "goo" + "gle.com", "Leaked email 'alice.smith@"),
        (
            "01ABCD-" + "23EF45-6789AB01ABCD-" + "23EF45-6789AB",
            "01ABCD-" + "23EF45-6789AB",
        ),
        (
            "gs://my-project-id-lakehouse01ABCD-" + "23EF45-6789AB",
            "01ABCD-" + "23EF45-6789AB",
        ),
        ("alice.smith@" + "goo" + "gle.comsc://remote-cluster:15002", "Leaked email 'alice.smith@"),
        ("alice.smith@" + "goo" + "gle.coms3://bucket/key", "Leaked email 'alice.smith@"),
        ("sa@real-customer-prod-01.iam.gserviceaccount.comsc://remote:15002", "Leaked email 'sa@"),
        ("projects/my-project-id" + "go/internal-shortlink", "Internal shortlink 'go/internal-shortlink'"),
        ("<user>@" + "goo" + "gle.com</user>", "Leaked email '<user>@"),
        ("<proj_number>@developer.gserviceaccount.com</proj_number>", "Leaked email '<proj_number>@"),
        (
            "billingAccounts/000000-000000-00000001ABCD-" + "23EF45-6789AB",
            "01ABCD-" + "23EF45-6789AB",
        ),
        (
            "billingAccounts/01ABCD-" + "23EF45-6789AB000000-000000-000000",
            "billingAccounts/01ABCD-" + "23EF45-6789AB",
        ),
        ("**al***ce@" + "goo" + "gle.com*", "Leaked email 'ce@"),
        ("*al***ce@" + "goo" + "gle.com**", "Leaked email 'ce@"),
        ("***al***ce@" + "goo" + "gle.com**", "Leaked email 'ce@"),
        ("**al***ce@" + "goo" + "gle.com***", "Leaked email 'ce@"),
        ("**s.gupta***55@" + "goo" + "gle.com*", "Leaked email '55@"),
        ("alice@" + "goo" + "gle.combq://proj.ds.tbl", "Leaked email 'alice@"),
        (
            "organizations/000000000000" + "AIza" + "SyD-1234567890abcdef1234567890abcde",
            "Leaked OAuth/API token",
        ),
        (
            "folders/000000000000" + "ya" + "29.a0AfH6SMBx1234567890abcdef",
            "Leaked OAuth/API token",
        ),
        (
            "organizations/000000000000" + "file:" + "///tmp/data.parquet",
            "Leaked local file URI",
        ),
        (
            "organizations/000000000000" + "go/spark-internal-doc",
            "Internal shortlink 'go/spark-internal-doc'",
        ),
        (
            "organizations/000000000000billingAccounts/01ABCD-" + "23EF45-6789AB",
            "billingAccounts/01ABCD-" + "23EF45-6789AB",
        ),
        (
            "gs://real-customer-prod-99-lakehouse\x1b[32mlearner@example.com",
            "gs://real-customer-prod-99-lakehouse",
        ),
        (
            "9A8B7C-" + "6D5E4F-3A2B1C\x1b[32mlearner@example.com",
            "9A8B7C-" + "6D5E4F-3A2B1C",
        ),
    ],
)
def test_html_tag_star_mask_gsa_smuggling_and_concat_leaks(
    tmp_path: Path,
    dirty_line: str,
    expected: str,
) -> None:
    rel = "workshops/apache-spark-ml/01_connect/01.1_arch/lab.ipynb"
    nb_file = _write_valid_nb(tmp_path / rel, rel, cloud=True, bq=True)
    raw = json.loads(nb_file.read_text(encoding="utf-8"))
    raw["cells"][3]["execution_count"] = 1
    raw["cells"][3]["outputs"] = [{"output_type": "stream", "name": "stdout", "text": [dirty_line + "\n"]}]
    errs = "\n".join(check_notebooks.check_executed_output_hygiene(nb_file, raw["cells"], {}))
    assert expected in errs, f"Missed {dirty_line!r}: {errs!r}"
    if dirty_line == "projects/cust-prod-01projects/cust-prod-02":
        assert "projects/cust-prod-02" in errs, f"Missed second concat slug in {errs!r}"


def test_update_display_data_and_extra_notebook_channels_scanned(tmp_path: Path) -> None:
    rel = "workshops/apache-spark-ml/01_connect/01.1_arch/lab.ipynb"
    nb_file = _write_valid_nb(tmp_path / rel, rel, cloud=True, bq=True)
    raw = json.loads(nb_file.read_text(encoding="utf-8"))
    raw["cells"][3]["execution_count"] = 1

    upd_nb = json.loads(json.dumps(raw))
    upd_nb["cells"][3]["outputs"] = [
        {
            "output_type": "update_display_data",
            "data": {"text/plain": "projects/cust-upd-proj-01"},
            "metadata": {},
            "transient": {"display_id": "projects/cust-transient-02"},
            "extra_out": "projects/cust-extra-out-03",
        },
        {
            "output_type": "stream",
            "name": "stdout-alice@" + "goo" + "gle.com",
            "text": ["ok\n"],
        },
    ]
    upd_errs = "\n".join(check_notebooks.check_executed_output_hygiene(nb_file, upd_nb["cells"], {}))
    assert "projects/cust-upd-proj-01" in upd_errs
    assert "projects/cust-transient-02" in upd_errs
    assert "projects/cust-extra-out-03" in upd_errs
    assert "alice@" in upd_errs

    extra_nb = json.loads(json.dumps(raw))
    extra_nb["x_custom_root"] = "projects/cust-root-proj-04"
    extra_nb["cells"][1]["x_custom_cell"] = "projects/cust-cell-proj-05"
    extra_nb["cells"][1]["id"] = {"nested_id": "projects/cust-non-str-id-06"}
    extra_nb["cells"][1]["outputs"] = [
        {"output_type": "stream", "name": "stdout", "text": ["projects/cust-md-out-07\n"]}
    ]
    extra_nb["cells"][3]["execution_count"] = "projects/cust-exec-count-08"
    nb_file.write_text(json.dumps(extra_nb), encoding="utf-8")
    file_errs = "\n".join(check_notebooks.check_notebook_file(nb_file))
    assert "projects/cust-root-proj-04" in file_errs
    assert "projects/cust-cell-proj-05" in file_errs
    assert "projects/cust-non-str-id-06" in file_errs
    assert "projects/cust-md-out-07" in file_errs
    assert "projects/cust-exec-count-08" in file_errs


def test_adv_scaffold_notebook_upgrade_existing_and_cli_gates(tmp_path: Path) -> None:
    """Tier 5 White-Box Gap G3: Exercise scaffold_notebook.upgrade_existing_notebook across Spark vs raw demos."""
    import importlib.util

    scaffold_script = resolve_harness_path(
        "skills", "repo-notebook-creator", "scripts", "scaffold_notebook.py", skip_if_missing=True
    )
    if not scaffold_script.is_file():
        pytest.skip(f"Missing local skill script: {scaffold_script}")
    spec = importlib.util.spec_from_file_location("scaffold_nb_adv", scaffold_script)
    assert spec and spec.loader
    sn = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sn)

    spark_nb_path = tmp_path / "workshops" / "apache-spark-ml" / "01-test" / "lesson.ipynb"
    rc = sn.main(
        [
            "--profile",
            "workshop-gcp",
            "--path",
            str(spark_nb_path),
            "--title",
            "Spark Lesson",
            "--repo-root",
            str(tmp_path),
            "--overwrite",
        ]
    )
    assert rc == 0
    nb_data = json.loads(spark_nb_path.read_text(encoding="utf-8"))
    nb_data["cells"][0]["outputs"] = [{"output_type": "stream", "name": "stdout", "text": ["dirty\n"]}]
    nb_data["cells"][0]["execution_count"] = 99
    nb_data["cells"][1]["source"] = [
        line for line in nb_data["cells"][1]["source"] if "BigQuery Studio" not in line
    ]
    nb_data["cells"][4]["outputs"] = [{"output_type": "stream", "name": "stdout", "text": ["keep_me\n"]}]
    nb_data["cells"][4]["execution_count"] = 1
    spark_nb_path.write_text(json.dumps(nb_data), encoding="utf-8")

    sn.upgrade_existing_notebook(spark_nb_path, repo_root=tmp_path, preserve_outputs=False)
    upgraded = json.loads(spark_nb_path.read_text(encoding="utf-8"))
    assert upgraded["cells"][0]["outputs"] == []
    assert upgraded["cells"][0]["execution_count"] is None
    assert "BigQuery Studio" in "".join(upgraded["cells"][1]["source"])
    assert upgraded["cells"][4]["outputs"] != []


def test_adv_check_notebooks_stdlib_validator_dunder_file_and_executed_outputs(tmp_path: Path) -> None:
    """Tier 5 White-Box Gap G5: Exercise stdlib schema validator, function-scoped locals() __file__, and require_executed_outputs."""
    dummy_path = tmp_path / "dummy.ipynb"
    assert check_notebooks._validate_nb_schema_stdlib(
        dummy_path, {"nbformat": 4, "metadata": "not-a-dict", "cells": []}, []
    )
    assert (
        check_notebooks.find_unguarded_dunder_file(
            ast.parse('def f():\n    if "__file__" in locals():\n        return __file__\n')
        )
        == [3]
    )
    assert (
        check_notebooks.find_unguarded_dunder_file(
            ast.parse('if "__file__" not in globals():\n    raise RuntimeError("no file")\np = __file__\n')
        )
        == []
    )

    rel = "workshops/apache-spark-ml/01_connect/01.1_arch/lab.ipynb"
    nb_file = _write_valid_nb(tmp_path / rel, rel, cloud=True, bq=True)
    exec_errs = "\n".join(
        check_notebooks.check_notebook_file(
            nb_file,
            require_clean_outputs=True,
            require_executed_outputs=True,
        )
    )
    assert "Expected executed outputs in code cell 3" in exec_errs


def test_gcp_lakehouse_architecture_5_badge_and_preserved_outputs(tmp_path: Path) -> None:
    rel = "workshops/gcp-lakehouse-architecture/01_lakehouse/01.1_arch/demo.ipynb"
    assert check_notebooks.WORKSHOP_EXPECTED_BADGES["gcp-lakehouse-architecture"] == 5
    assert "gcp-lakehouse-architecture" in check_notebooks.ALLOW_EXECUTED_OUTPUTS_WORKSHOPS

    nb_four = _write_valid_nb(tmp_path / rel, rel, cloud=True, bq=False)
    assert any(
        "Expected 5 launch badges for workshop 'gcp-lakehouse-architecture', got 4" in e
        for e in check_notebooks.check_notebook_file(nb_four)
    )

    nb_five = _write_valid_nb(tmp_path / rel, rel, cloud=True, bq=True)
    assert check_notebooks.check_notebook_file(nb_five, require_clean_outputs=True) == []
    assert any(
        "Expected executed outputs in code cell 3" in e
        for e in check_notebooks.check_notebook_file(
            nb_five, require_clean_outputs=True, require_executed_outputs=True
        )
    )

    raw = json.loads(nb_five.read_text(encoding="utf-8"))
    raw["cells"][3]["execution_count"] = 1
    raw["cells"][3]["outputs"] = [{"output_type": "stream", "name": "stdout", "text": ["Project: my-project-id\n"]}]
    nb_five.write_text(json.dumps(raw), encoding="utf-8")
    assert check_notebooks.check_notebook_file(nb_five, require_clean_outputs=True, require_executed_outputs=True) == []


def test_knowledge_catalog_conversational_ai_5_badge_and_preserved_outputs(tmp_path: Path) -> None:
    rel = "workshops/knowledge-catalog-conversational-ai/01_catalog/01.1_core/demo.ipynb"
    assert check_notebooks.WORKSHOP_EXPECTED_BADGES["knowledge-catalog-conversational-ai"] == 5
    assert "knowledge-catalog-conversational-ai" in check_notebooks.ALLOW_EXECUTED_OUTPUTS_WORKSHOPS

    nb_four = _write_valid_nb(tmp_path / rel, rel, cloud=True, bq=False)
    assert any(
        "Expected 5 launch badges for workshop 'knowledge-catalog-conversational-ai', got 4" in e
        for e in check_notebooks.check_notebook_file(nb_four)
    )

    nb_five = _write_valid_nb(tmp_path / rel, rel, cloud=True, bq=True)
    assert check_notebooks.check_notebook_file(nb_five, require_clean_outputs=True) == []
    assert any(
        "Expected executed outputs in code cell 3" in e
        for e in check_notebooks.check_notebook_file(
            nb_five, require_clean_outputs=True, require_executed_outputs=True
        )
    )

    raw = json.loads(nb_five.read_text(encoding="utf-8"))
    raw["cells"][3]["execution_count"] = 1
    raw["cells"][3]["outputs"] = [{"output_type": "stream", "name": "stdout", "text": ["Project: my-project-id\n"]}]
    nb_five.write_text(json.dumps(raw), encoding="utf-8")
    assert check_notebooks.check_notebook_file(nb_five, require_clean_outputs=True, require_executed_outputs=True) == []


load_tests = make_unittest_loader(__file__)


