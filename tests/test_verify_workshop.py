"""Unit tests for tools/verify_workshop.py, tools/run_workshop_scripts.py, and scaffold_notebook.py."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path

import nbformat
import pytest
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

from tests.conftest import make_unittest_loader, resolve_harness_path
from tools import check_notebooks, run_workshop_scripts, verify_workshop

AUTHOR_LINE = "**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)"
LICENSE_SOURCE = (
    "# @title Copyright & License (click to expand)\n"
    "# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)\n"
    "#\n"
    '# Licensed under the Apache License, Version 2.0 (the "License");\n'
    "#     https://www.apache.org/licenses/LICENSE-2.0"
)
REAL_REPO_ROOT = Path(__file__).resolve().parent.parent


def _make_clean_ml_notebook(nb_path: Path, rel_repo_path: str, *, extra_md: str = "") -> Path:
    nb_path.parent.mkdir(parents=True, exist_ok=True)
    slug = "ersantosnet/gcp-ai-engineering"
    colab_u = f"https://colab.research.google.com/github/{slug}/blob/main/{rel_repo_path}"
    gh_u = f"https://github.com/{slug}/blob/main/{rel_repo_path}"
    badges = (
        f'<table>\n  <tr>\n    <td><a href="{colab_u}">Open in Colab</a></td>\n'
        f'    <td><a href="{gh_u}">View on GitHub</a></td>\n  </tr>\n</table>'
    )
    nb = new_notebook()
    c0 = new_code_cell(LICENSE_SOURCE, metadata={"tags": ["license"], "cellView": "form"})
    c1 = new_markdown_cell(f"# Synthetic Workshop Lab\n\n{badges}\n\n{AUTHOR_LINE}\n\nOverview.{extra_md}")
    c2 = new_code_cell("import sys\n", metadata={"tags": ["setup"]})
    c3 = new_code_cell("val = 21 * 2\n")
    nb.cells = [c0, c1, c2, c3]
    for idx, c in enumerate(nb.cells):
        c["id"] = f"cell-{idx:02d}"
    nbformat.write(nb, nb_path)
    return nb_path


def _make_spark_5badge_notebook(
    nb_path: Path,
    rel_repo_path: str,
    *,
    executed: bool = True,
    extra_md: str = "",
) -> Path:
    nb_path.parent.mkdir(parents=True, exist_ok=True)
    slug = "ersantosnet/gcp-ai-engineering"
    raw_u = f"https://raw.githubusercontent.com/{slug}/main/{rel_repo_path}"
    enc_u = urllib.parse.quote(raw_u, safe=":")
    links = [
        f"https://colab.research.google.com/github/{slug}/blob/main/{rel_repo_path}",
        f"https://console.cloud.google.com/vertex-ai/colab/import/{enc_u}",
        f"https://console.cloud.google.com/vertex-ai/workbench/deploy-notebook?download_url={raw_u}",
        f"https://console.cloud.google.com/bigquery/import?url={raw_u}",
        f"https://github.com/{slug}/blob/main/{rel_repo_path}",
    ]
    tds = "\n".join(f'    <td><a href="{u}">badge</a></td>' for u in links)
    badges = f"<table>\n  <tr>\n{tds}\n  </tr>\n</table>"
    nb = new_notebook()
    c0 = new_code_cell(LICENSE_SOURCE, metadata={"tags": ["license"], "cellView": "form"})
    c1 = new_markdown_cell(f"# Spark Cloud Lab\n\n{badges}\n\n{AUTHOR_LINE}\n\nOverview.{extra_md}")
    c2 = new_code_cell("import sys\n", metadata={"tags": ["setup"]})
    c3 = new_code_cell("auc = 0.95\n")
    nb.cells = [c0, c1, c2, c3]
    for idx, c in enumerate(nb.cells):
        c["id"] = f"cell-{idx:02d}"
    raw_dict = json.loads(nbformat.writes(nb))
    if executed:
        raw_dict["cells"][3]["execution_count"] = 1
        raw_dict["cells"][3]["outputs"] = [
            {"output_type": "stream", "name": "stdout", "text": ["Project: my-project-id · AUC=0.95\n"]}
        ]
    nb_path.write_text(json.dumps(raw_dict, indent=1) + "\n", encoding="utf-8")
    return nb_path


def _populate_minimal_bq_ai_workshop(
    fake_repo: Path,
    ws_dir: Path,
    *,
    urls: list[str],
    executed_nb: bool = True,
) -> list[str]:
    """Create a minimal valid `bigquery-ai-ml-bigframes` tree for unit tests and return tracked rel paths."""
    ws_dir.mkdir(parents=True, exist_ok=True)
    (fake_repo / "learning" / "00-math-for-ai").mkdir(parents=True, exist_ok=True)
    (fake_repo / "learning" / "00-math-for-ai" / "concept_index.md").write_text("# Index\n", encoding="utf-8")

    for hub, count in [("lectures", 9), ("architectures", 10), ("cheatsheets", 7), ("slides", 3)]:
        hdir = ws_dir / hub
        hdir.mkdir(parents=True, exist_ok=True)
        (hdir / "README.md").write_text(f"# {hub.title()} Index\n\nOverview.\n", encoding="utf-8")
        for i in range(1, count + 1):
            (hdir / f"{i:02d}_{hub[:-1]}.md").write_text(
                f"# {hub.title()} {i}\n\nCanonical `gemini-3.8-flash` reference.\n",
                encoding="utf-8",
            )

    (ws_dir / "references").mkdir(parents=True, exist_ok=True)
    ref_lines = ["# Official BigQuery Documentation References\n\n"] + [
        f"- [Doc {idx}]({u})\n" for idx, u in enumerate(urls, 1)
    ]
    (ws_dir / "references" / "README.md").write_text("".join(ref_lines), encoding="utf-8")
    (ws_dir / "INSTRUCTOR_GUIDE.md").write_text("# Instructor Guide\n\nSchedules and guardrails.\n", encoding="utf-8")

    (ws_dir / "data").mkdir(parents=True, exist_ok=True)
    (ws_dir / "data" / "bq_ai_docs_urls.json").write_text(
        json.dumps({"total_unique_urls": len(urls), "urls": urls}, indent=2) + "\n",
        encoding="utf-8",
    )
    (ws_dir / "README.md").write_text(
        "# BigQuery AI Workshop\n\n" + "\n".join(f"- [Ref]({u})" for u in urls) + "\n",
        encoding="utf-8",
    )

    lesson_idx = 0
    first_lesson_dir: Path | None = None
    last_lesson_dir: Path | None = None
    for mod in range(1, 10):
        for sub in range(1, 5):
            lesson_idx += 1
            ldir = ws_dir / f"0{mod}_module_{mod}" / f"0{mod}.{sub}_lesson_{lesson_idx:02d}"
            ldir.mkdir(parents=True, exist_ok=True)
            if first_lesson_dir is None:
                first_lesson_dir = ldir
            last_lesson_dir = ldir
            body_lines = [
                f"# Lesson 0{mod}.{sub} — BigQuery AI\n",
                "\n",
                "## 🧠 Intuition First\n",
                "\n",
                "See [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md).\n",
                "\n",
            ] + [
                f"Concept detail line {ln}: Live-first BigQuery AI SQL and BigFrames.\n"
                for ln in range(1, 152)
            ]
            (ldir / "README.md").write_text("".join(body_lines), encoding="utf-8")

    assert first_lesson_dir is not None and last_lesson_dir is not None
    nb_rel = first_lesson_dir.relative_to(fake_repo).as_posix() + "/demo.ipynb"
    _make_spark_5badge_notebook(first_lesson_dir / "demo.ipynb", nb_rel, executed=executed_nb)

    (first_lesson_dir / "demo.py").write_text(
        'import os\nassert "BQ_AI_LAB_LEDGER_PATH" in os.environ\nprint("demo ok")\n',
        encoding="utf-8",
    )
    (first_lesson_dir / "solution.py").write_text('print("solution ok")\n', encoding="utf-8")
    (first_lesson_dir / "exercise.py").write_text('raise NotImplementedError("TODO student")\n', encoding="utf-8")
    (last_lesson_dir / "grade.py").write_text('print("SCORE: 100/100")\n', encoding="utf-8")

    (ws_dir / "bq_ai_lab").mkdir(parents=True, exist_ok=True)
    (ws_dir / "bq_ai_lab" / "config.py").write_text("DEFAULT_STUDIO_PORT = 8091\n", encoding="utf-8")
    (ws_dir / "infra").mkdir(parents=True, exist_ok=True)
    (ws_dir / "infra" / "bootstrap_bigquery_ai.py").write_text("raise SystemExit(99)\n", encoding="utf-8")

    (ws_dir / "studio" / "static").mkdir(parents=True, exist_ok=True)
    (ws_dir / "studio" / "app.py").write_text(
        'STUDIO_HOST = "127.0.0.1"\n'
        'STUDIO_PORT = 8091\n'
        'def run_server(uvicorn_mod):\n'
        '    uvicorn_mod.run("studio.app:app", host=STUDIO_HOST, port=STUDIO_PORT)\n',
        encoding="utf-8",
    )
    (ws_dir / "studio" / "preview_fixtures.py").write_text(
        'class FakeStudioPreview:\n    pass\n',
        encoding="utf-8",
    )
    (ws_dir / "studio" / "static" / "app.js").write_text(
        'function render(el, msg) { el.textContent = msg; }\n',
        encoding="utf-8",
    )
    (ws_dir / "tests").mkdir(parents=True, exist_ok=True)
    (ws_dir / "tests" / "test_studio_app.py").write_text(
        'def test_studio_offline_preview() -> None:\n    assert True\n',
        encoding="utf-8",
    )

    return sorted(
        p.relative_to(fake_repo).as_posix()
        for p in ws_dir.rglob("*")
        if p.is_file()
    )


def test_bigquery_ai_ml_bigframes_gate_and_script_runner_verification(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    fake_repo = tmp_path / "repo"
    ws_dir = fake_repo / "workshops" / "bigquery-ai-ml-bigframes"
    ws_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(["/usr/bin/git", "init", "-q"], cwd=fake_repo, check=True)  # noqa: S603, RUF100

    monkeypatch.setattr(verify_workshop, "REPO_ROOT", fake_repo)
    monkeypatch.setattr(run_workshop_scripts, "REPO_ROOT", fake_repo)
    monkeypatch.setattr(check_notebooks, "REPO_ROOT", fake_repo)

    urls = [
        "https://docs.cloud.google.com/bigquery/docs/generative-ai-overview",
        "https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-generate",
        "https://docs.cloud.google.com/bigquery/docs/reference/mcp/tools_list/execute_sql_readonly",
    ]
    _populate_minimal_bq_ai_workshop(fake_repo, ws_dir, urls=urls, executed_nb=True)
    first_lesson_dir = ws_dir / "01_module_1" / "01.1_lesson_01"
    nb_path = first_lesson_dir / "demo.ipynb"
    nb_rel = nb_path.relative_to(fake_repo).as_posix()

    # 1. Script discovery excludes bq_ai_lab/, infra/, studio/, tests/ and runs live-first (no --dry-run)
    discovered = run_workshop_scripts.discover_scripts(ws_dir)
    assert [(p.name, extra, allow_ni) for p, extra, allow_ni in discovered] == [
        ("demo.py", [], False),
        ("exercise.py", [], True),
        ("solution.py", [], False),
        ("grade.py", [], False),
    ]

    # 2. Offline default and --live-gcp modes both pass (including isolated BQ_AI_LAB_LEDGER_PATH)
    assert (
        verify_workshop.verify_single_workshop("bigquery-ai-ml-bigframes", strict_docs=True, live_gcp=False)
        is True
    )
    assert (
        verify_workshop.verify_single_workshop(
            "bigquery-ai-ml-bigframes", strict_docs=True, live_gcp=True, workers=4
        )
        is True
    )

    # 3. Gate 1: Retired display-name guard is strictly enabled on bigquery-ai-ml-bigframes
    first_rm = first_lesson_dir / "README.md"
    orig_rm = first_rm.read_text(encoding="utf-8")
    first_rm.write_text(orig_rm + "\nUse " + "Gemini 2.5 " + "Pro here.\n", encoding="utf-8")
    assert verify_workshop.verify_single_workshop("bigquery-ai-ml-bigframes", skip_scripts=True) is False
    first_rm.write_text(orig_rm, encoding="utf-8")

    # 4. Gate 2: Unexecuted notebook passes offline default, fails --live-gcp
    _make_spark_5badge_notebook(nb_path, nb_rel, executed=False)
    assert verify_workshop.verify_single_workshop("bigquery-ai-ml-bigframes", skip_scripts=True, live_gcp=False) is True
    assert verify_workshop.verify_single_workshop("bigquery-ai-ml-bigframes", skip_scripts=True, live_gcp=True) is False
    _make_spark_5badge_notebook(nb_path, nb_rel, executed=True)

    # 5. Gate 4 negative checks: hubs, INSTRUCTOR_GUIDE, lesson depth, Intuition First, math guard
    cs_7 = ws_dir / "cheatsheets" / "07_cheatsheet.md"
    cs_7_txt = cs_7.read_text(encoding="utf-8")
    cs_7.unlink()
    assert verify_workshop.verify_single_workshop("bigquery-ai-ml-bigframes", skip_scripts=True) is False
    cs_7.write_text(cs_7_txt, encoding="utf-8")

    ig = ws_dir / "INSTRUCTOR_GUIDE.md"
    ig_txt = ig.read_text(encoding="utf-8")
    ig.unlink()
    assert verify_workshop.verify_single_workshop("bigquery-ai-ml-bigframes", skip_scripts=True) is False
    ig.write_text(ig_txt, encoding="utf-8")

    first_rm.write_text("# Short\n\n## 🧠 Intuition First\n\nOnly 4 lines.\n", encoding="utf-8")
    assert verify_workshop.verify_single_workshop("bigquery-ai-ml-bigframes", skip_scripts=True) is False
    first_rm.write_text(orig_rm.replace("## 🧠 Intuition First", "## Overview"), encoding="utf-8")
    assert verify_workshop.verify_single_workshop("bigquery-ai-ml-bigframes", skip_scripts=True) is False
    first_rm.write_text(
        orig_rm.replace(
            "See [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md).",
            "Unlinked formula $k = 60$.",
        ),
        encoding="utf-8",
    )
    assert verify_workshop.verify_single_workshop("bigquery-ai-ml-bigframes", skip_scripts=True) is False
    first_rm.write_text(orig_rm, encoding="utf-8")

    # 6. Gate 4 URL coverage: must exist in BOTH references/README.md AND non-references workshop .md files
    ref_rm = ws_dir / "references" / "README.md"
    orig_ref = ref_rm.read_text(encoding="utf-8")
    ref_rm.write_text(f"# Refs\n\n- [Only One]({urls[0]})\n", encoding="utf-8")
    assert verify_workshop.verify_single_workshop("bigquery-ai-ml-bigframes", skip_scripts=True) is False
    ref_rm.write_text(orig_ref, encoding="utf-8")

    ws_root_rm = ws_dir / "README.md"
    orig_ws_root_rm = ws_root_rm.read_text(encoding="utf-8")
    ws_root_rm.write_text(f"# BigQuery AI Workshop\n\n- [Only One]({urls[0]})\n", encoding="utf-8")
    assert verify_workshop.verify_single_workshop("bigquery-ai-ml-bigframes", skip_scripts=True) is False
    ws_root_rm.write_text(orig_ws_root_rm, encoding="utf-8")

    # 7. Gate 4 anti-fake AST on lesson .py and demo.ipynb (while allowing grade.py & studio/preview_fixtures.py)
    demo_py = first_lesson_dir / "demo.py"
    orig_demo = demo_py.read_text(encoding="utf-8")
    for bad_snippet in (
        "from studio import preview_fixtures\n",
        "class FakeBqClient:\n    pass\n",
        "def simulate_gemini():\n    return 'ok'\n",
        "has_api_key = True\n",
        "try:\n    pass\nexcept Exception:\n    print('using simulated response')\n",
    ):
        demo_py.write_text(bad_snippet, encoding="utf-8")
        assert verify_workshop.verify_single_workshop("bigquery-ai-ml-bigframes", skip_scripts=True) is False
    demo_py.write_text(orig_demo, encoding="utf-8")

    # 8. Gate 4 Studio safety: reject 0.0.0.0 bind, /healthz, native dialog, and unsafe DOM sinks
    app_py = ws_dir / "studio" / "app.py"
    orig_app_py = app_py.read_text(encoding="utf-8")
    app_py.write_text(orig_app_py.replace("127.0.0.1", "0.0.0.0"), encoding="utf-8")
    assert verify_workshop.verify_single_workshop("bigquery-ai-ml-bigframes", skip_scripts=True) is False
    app_py.write_text(orig_app_py + '\n@app.get("/healthz")\ndef hz():\n    return {}\n', encoding="utf-8")
    assert verify_workshop.verify_single_workshop("bigquery-ai-ml-bigframes", skip_scripts=True) is False
    app_py.write_text(orig_app_py, encoding="utf-8")

    app_js = ws_dir / "studio" / "static" / "app.js"
    orig_js = app_js.read_text(encoding="utf-8")
    for bad_js in (
        'function bad() { window.alert("no"); }\n',
        'function bad(el, x) { el.innerHTML = x; }\n',
        'function bad(el, x) { el.insertAdjacentHTML("beforeend", x); }\n',
    ):
        app_js.write_text(bad_js, encoding="utf-8")
        assert verify_workshop.verify_single_workshop("bigquery-ai-ml-bigframes", skip_scripts=True) is False
    app_js.write_text(orig_js, encoding="utf-8")

    assert verify_workshop.verify_single_workshop("bigquery-ai-ml-bigframes", skip_scripts=True) is True


def _populate_minimal_lakehouse_workshop(
    fake_repo: Path,
    ws_dir: Path,
    *,
    urls: list[str],
    executed_nb: bool = True,
) -> list[str]:
    """Create a minimal valid `gcp-lakehouse-architecture` tree for unit tests."""
    ws_dir.mkdir(parents=True, exist_ok=True)
    (fake_repo / "learning" / "00-math-for-ai").mkdir(parents=True, exist_ok=True)
    (fake_repo / "learning" / "00-math-for-ai" / "concept_index.md").write_text("# Index\n", encoding="utf-8")

    for hub, count in [("lectures", 10), ("architectures", 11), ("cheatsheets", 9), ("slides", 4)]:
        hdir = ws_dir / hub
        hdir.mkdir(parents=True, exist_ok=True)
        (hdir / "README.md").write_text(f"# {hub.title()} Index\n\nOverview.\n", encoding="utf-8")
        for i in range(1, count + 1):
            (hdir / f"{i:02d}_{hub[:-1]}.md").write_text(
                f"# {hub.title()} {i}\n\nCanonical `gemini-3.8-flash` Lakehouse reference.\n",
                encoding="utf-8",
            )

    (ws_dir / "references").mkdir(parents=True, exist_ok=True)
    ref_lines = ["# Official Lakehouse Documentation References\n\n"] + [
        f"- [Doc {idx}]({u})\n" for idx, u in enumerate(urls, 1)
    ]
    (ws_dir / "references" / "README.md").write_text("".join(ref_lines), encoding="utf-8")
    (ws_dir / "INSTRUCTOR_GUIDE.md").write_text("# Instructor Guide\n\nPacing and guardrails.\n", encoding="utf-8")

    (ws_dir / "data").mkdir(parents=True, exist_ok=True)
    (ws_dir / "data" / "lakehouse_docs_urls.json").write_text(
        json.dumps({"total_unique_urls": len(urls), "urls": urls}, indent=2) + "\n",
        encoding="utf-8",
    )
    (ws_dir / "README.md").write_text(
        "# Google Cloud Lakehouse Architecture Workshop\n\n"
        + "\n".join(f"- [Ref]({u})" for u in urls)
        + "\n",
        encoding="utf-8",
    )

    lesson_idx = 0
    first_lesson_dir: Path | None = None
    last_lesson_dir: Path | None = None
    for mod in range(1, 11):
        for sub in range(1, 5):
            lesson_idx += 1
            ldir = ws_dir / f"{mod:02d}_module_{mod:02d}" / f"{mod:02d}.{sub}_lesson_{lesson_idx:02d}"
            ldir.mkdir(parents=True, exist_ok=True)
            if first_lesson_dir is None:
                first_lesson_dir = ldir
            last_lesson_dir = ldir
            body_lines = [
                f"# Lesson {mod:02d}.{sub} — Lakehouse Architecture\n",
                "\n",
                "## 🧠 Intuition First\n",
                "\n",
                "See [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md).\n",
                "\n",
            ] + [
                f"Concept detail line {ln}: Dual-location Iceberg REST and Knowledge Catalog.\n"
                for ln in range(1, 152)
            ]
            (ldir / "README.md").write_text("".join(body_lines), encoding="utf-8")

    assert first_lesson_dir is not None and last_lesson_dir is not None
    nb_rel = first_lesson_dir.relative_to(fake_repo).as_posix() + "/demo.ipynb"
    _make_spark_5badge_notebook(first_lesson_dir / "demo.ipynb", nb_rel, executed=executed_nb)

    (first_lesson_dir / "demo.py").write_text(
        'import os\nassert "LAKEHOUSE_LAB_LEDGER_PATH" in os.environ\nprint("demo ok")\n',
        encoding="utf-8",
    )
    (first_lesson_dir / "solution.py").write_text('print("solution ok")\n', encoding="utf-8")
    (first_lesson_dir / "exercise.py").write_text('raise NotImplementedError("TODO student")\n', encoding="utf-8")
    (first_lesson_dir / "dag.py").write_text("raise SystemExit(99)\n", encoding="utf-8")
    (last_lesson_dir / "grade.py").write_text('print("SCORE: 100/100")\n', encoding="utf-8")

    (ws_dir / "lakehouse_lab").mkdir(parents=True, exist_ok=True)
    (ws_dir / "lakehouse_lab" / "config.py").write_text("DEFAULT_STUDIO_PORT = 8092\n", encoding="utf-8")
    (ws_dir / "infra").mkdir(parents=True, exist_ok=True)
    (ws_dir / "infra" / "bootstrap_lakehouse.py").write_text("raise SystemExit(99)\n", encoding="utf-8")

    (ws_dir / "studio" / "static").mkdir(parents=True, exist_ok=True)
    (ws_dir / "studio" / "app.py").write_text(
        'STUDIO_HOST = "127.0.0.1"\n'
        "STUDIO_PORT = 8092\n"
        "def run_server(uvicorn_mod):\n"
        '    uvicorn_mod.run("studio.app:app", host=STUDIO_HOST, port=STUDIO_PORT)\n',
        encoding="utf-8",
    )
    (ws_dir / "studio" / "preview_fixtures.py").write_text("class FakeStudioPreview:\n    pass\n", encoding="utf-8")
    (ws_dir / "studio" / "static" / "app.js").write_text(
        "function render(el, msg) { el.textContent = msg; }\n",
        encoding="utf-8",
    )
    (ws_dir / "tests").mkdir(parents=True, exist_ok=True)
    (ws_dir / "tests" / "test_studio_app.py").write_text(
        "def test_studio_offline_preview() -> None:\n    assert True\n",
        encoding="utf-8",
    )

    return sorted(p.relative_to(fake_repo).as_posix() for p in ws_dir.rglob("*") if p.is_file())


def test_gcp_lakehouse_architecture_gate_and_script_runner_verification(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    assert "gcp-lakehouse-architecture" in verify_workshop.WORKSHOP_NAMES
    assert verify_workshop.check_bq_ai_lesson_ast("from bq_ai_lab import fakes\n", "bq.py")
    assert verify_workshop.check_bq_ai_lesson_ast(
        "from lakehouse_lab import fakes\n", "lh.py", lab_package="lakehouse_lab"
    )
    assert verify_workshop.check_bq_ai_lesson_ast(
        "import lakehouse_lab.fakes\n", "lh.py", lab_package="lakehouse_lab"
    )

    fake_repo = tmp_path / "repo"
    ws_dir = fake_repo / "workshops" / "gcp-lakehouse-architecture"
    ws_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(["/usr/bin/git", "init", "-q"], cwd=fake_repo, check=True)  # noqa: S603, RUF100

    monkeypatch.setattr(verify_workshop, "REPO_ROOT", fake_repo)
    monkeypatch.setattr(run_workshop_scripts, "REPO_ROOT", fake_repo)
    monkeypatch.setattr(check_notebooks, "REPO_ROOT", fake_repo)

    # Includes root `/lakehouse/docs` (no subpath) + `/lakehouse/docs/public-datasets`
    urls = [
        "https://docs.cloud.google.com/lakehouse/docs",
        "https://docs.cloud.google.com/lakehouse/docs/introduction",
        "https://docs.cloud.google.com/lakehouse/docs/public-datasets",
    ]
    _populate_minimal_lakehouse_workshop(fake_repo, ws_dir, urls=urls, executed_nb=True)
    first_lesson_dir = ws_dir / "01_module_01" / "01.1_lesson_01"
    nb_path = first_lesson_dir / "demo.ipynb"
    nb_rel = nb_path.relative_to(fake_repo).as_posix()

    # 1. Script discovery excludes lakehouse_lab/, infra/, studio/, tests/, dag.py
    discovered = run_workshop_scripts.discover_scripts(ws_dir)
    assert [(p.name, extra, allow_ni) for p, extra, allow_ni in discovered] == [
        ("demo.py", [], False),
        ("exercise.py", [], True),
        ("solution.py", [], False),
        ("grade.py", [], False),
    ]

    # 2. Offline default and --live-gcp modes both pass with isolated LAKEHOUSE_LAB_LEDGER_PATH
    monkeypatch.delenv("LAKEHOUSE_LAB_LEDGER_PATH", raising=False)
    assert (
        verify_workshop.verify_single_workshop("gcp-lakehouse-architecture", strict_docs=True, live_gcp=False)
        is True
    )
    assert (
        verify_workshop.verify_single_workshop(
            "gcp-lakehouse-architecture", strict_docs=True, live_gcp=True, workers=4
        )
        is True
    )

    # 3. Gate 1: Retired display-name guard is strictly enabled
    first_rm = first_lesson_dir / "README.md"
    orig_rm = first_rm.read_text(encoding="utf-8")
    first_rm.write_text(orig_rm + "\nUse " + "Gemini 2.5 " + "Pro here.\n", encoding="utf-8")
    assert verify_workshop.verify_single_workshop("gcp-lakehouse-architecture", skip_scripts=True) is False
    first_rm.write_text(orig_rm, encoding="utf-8")

    # 4. Gate 2: Unexecuted notebook passes offline default, fails --live-gcp
    _make_spark_5badge_notebook(nb_path, nb_rel, executed=False)
    assert (
        verify_workshop.verify_single_workshop("gcp-lakehouse-architecture", skip_scripts=True, live_gcp=False)
        is True
    )
    assert (
        verify_workshop.verify_single_workshop("gcp-lakehouse-architecture", skip_scripts=True, live_gcp=True)
        is False
    )
    _make_spark_5badge_notebook(nb_path, nb_rel, executed=True)

    # 5. Gate 4 structural negative checks: hub count, INSTRUCTOR_GUIDE, lesson depth, Intuition First, math link
    cs_9 = ws_dir / "cheatsheets" / "09_cheatsheet.md"
    cs_9_txt = cs_9.read_text(encoding="utf-8")
    cs_9.unlink()
    assert verify_workshop.verify_single_workshop("gcp-lakehouse-architecture", skip_scripts=True) is False
    cs_9.write_text(cs_9_txt, encoding="utf-8")

    ig = ws_dir / "INSTRUCTOR_GUIDE.md"
    ig_txt = ig.read_text(encoding="utf-8")
    ig.unlink()
    assert verify_workshop.verify_single_workshop("gcp-lakehouse-architecture", skip_scripts=True) is False
    ig.write_text(ig_txt, encoding="utf-8")

    first_rm.write_text("# Short\n\n## 🧠 Intuition First\n\nOnly 4 lines.\n", encoding="utf-8")
    assert verify_workshop.verify_single_workshop("gcp-lakehouse-architecture", skip_scripts=True) is False
    first_rm.write_text(orig_rm.replace("## 🧠 Intuition First", "## Overview"), encoding="utf-8")
    assert verify_workshop.verify_single_workshop("gcp-lakehouse-architecture", skip_scripts=True) is False
    first_rm.write_text(
        orig_rm.replace(
            "See [Math Concept Index](../../../../learning/00-math-for-ai/concept_index.md).",
            "Unlinked formula $k = 60$.",
        ),
        encoding="utf-8",
    )
    assert verify_workshop.verify_single_workshop("gcp-lakehouse-architecture", skip_scripts=True) is False
    first_rm.write_text(orig_rm, encoding="utf-8")

    # 6. Gate 4 URL coverage: root `/lakehouse/docs` required in BOTH references/README.md and non-references .md
    ref_rm = ws_dir / "references" / "README.md"
    orig_ref = ref_rm.read_text(encoding="utf-8")
    ref_rm.write_text(f"# Refs\n\n- [Intro]({urls[1]})\n- [Public]({urls[2]})\n", encoding="utf-8")
    assert verify_workshop.verify_single_workshop("gcp-lakehouse-architecture", skip_scripts=True) is False
    ref_rm.write_text(orig_ref, encoding="utf-8")

    ws_root_rm = ws_dir / "README.md"
    orig_ws_root_rm = ws_root_rm.read_text(encoding="utf-8")
    ws_root_rm.write_text(f"# Lakehouse\n\n- [Intro]({urls[1]})\n- [Public]({urls[2]})\n", encoding="utf-8")
    assert verify_workshop.verify_single_workshop("gcp-lakehouse-architecture", skip_scripts=True) is False
    ws_root_rm.write_text(orig_ws_root_rm, encoding="utf-8")

    # 7. Gate 4 excluded-product guard (dynamically concatenated needles)
    for bad_prod in ("BigQuery " + "Omni", "Cloud Data " + "Fusion", "CD" + "AP"):
        first_rm.write_text(orig_rm + f"\nMentions {bad_prod}.\n", encoding="utf-8")
        assert verify_workshop.verify_single_workshop("gcp-lakehouse-architecture", skip_scripts=True) is False
    first_rm.write_text(orig_rm, encoding="utf-8")

    # 8. Gate 4 anti-fake AST (including lakehouse_lab.fakes) and Spark local[*] AST
    demo_py = first_lesson_dir / "demo.py"
    orig_demo = demo_py.read_text(encoding="utf-8")
    for bad_snippet in (
        "import lakehouse_lab.fakes\n",
        "from lakehouse_lab import fakes\n",
        "from studio import preview_fixtures\n",
        "class FakeCatalog:\n    pass\n",
        "def simulate_query():\n    return 'ok'\n",
        "has_api_key = True\n",
        "try:\n    pass\nexcept Exception:\n    print('using simulated fallback')\n",
        'SparkSession.builder.master("local[*]")\n',
    ):
        demo_py.write_text(bad_snippet, encoding="utf-8")
        assert verify_workshop.verify_single_workshop("gcp-lakehouse-architecture", skip_scripts=True) is False
    demo_py.write_text(orig_demo, encoding="utf-8")

    # 9. Gate 4 Studio safety: 0.0.0.0 bind, reserved health path, native dialog, unsafe DOM
    app_py = ws_dir / "studio" / "app.py"
    orig_app_py = app_py.read_text(encoding="utf-8")
    app_py.write_text(orig_app_py.replace("127.0.0.1", "0.0.0.0"), encoding="utf-8")
    assert verify_workshop.verify_single_workshop("gcp-lakehouse-architecture", skip_scripts=True) is False
    bad_health = "/" + "health" + "z"
    app_py.write_text(orig_app_py + f'\n@app.get("{bad_health}")\ndef hz():\n    return {{}}\n', encoding="utf-8")
    assert verify_workshop.verify_single_workshop("gcp-lakehouse-architecture", skip_scripts=True) is False
    app_py.write_text(orig_app_py, encoding="utf-8")

    app_js = ws_dir / "studio" / "static" / "app.js"
    orig_js = app_js.read_text(encoding="utf-8")
    for bad_js in (
        'function bad() { window.alert("no"); }\n',
        "function bad(el, x) { el.innerHTML = x; }\n",
    ):
        app_js.write_text(bad_js, encoding="utf-8")
        assert verify_workshop.verify_single_workshop("gcp-lakehouse-architecture", skip_scripts=True) is False
    app_js.write_text(orig_js, encoding="utf-8")

    assert verify_workshop.verify_single_workshop("gcp-lakehouse-architecture", skip_scripts=True) is True


def test_adv_verify_workshop_unknown_prefix_clean_outputs_strict_docs_and_cli_main(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    fake_repo = tmp_path / "repo"
    ws_rel = "workshops/machine-learning"
    nb_rel = f"{ws_rel}/01_intro/lab.ipynb"
    md_rel = f"{ws_rel}/README.md"
    sql_rel = f"{ws_rel}/query.sql"

    nb_file = _make_clean_ml_notebook(fake_repo / nb_rel, nb_rel)
    md_file = fake_repo / md_rel
    md_file.write_text("# Machine Learning Workshop\n\nSee [Lab](01_intro/lab.ipynb).\n", encoding="utf-8")
    sql_file = fake_repo / sql_rel
    sql_file.write_text("SELECT 1 AS ok;\n", encoding="utf-8")

    monkeypatch.setattr(verify_workshop, "REPO_ROOT", fake_repo)
    monkeypatch.setattr(
        verify_workshop.subprocess,
        "check_output",
        lambda *_a, **_kw: f"{nb_rel}\n{md_rel}\n{sql_rel}\n",
    )

    # 1. Unknown workshop returns False immediately
    assert verify_workshop.verify_single_workshop("nonexistent-ws", skip_scripts=True) is False

    # 2. Clean notebook + valid docs + 'workshops/' prefix stripping passes
    assert (
        verify_workshop.verify_single_workshop(
            "workshops/machine-learning/",
            skip_scripts=True,
            strict_docs=True,
        )
        is True
    )

    # 3. Dirty outputs in .ipynb MUST fail verify_single_workshop (require_clean_outputs=True)
    raw = json.loads(nb_file.read_text(encoding="utf-8"))
    raw["cells"][3]["execution_count"] = 1
    raw["cells"][3]["outputs"] = [{"output_type": "stream", "name": "stdout", "text": ["42\n"]}]
    nb_file.write_text(json.dumps(raw), encoding="utf-8")
    assert verify_workshop.verify_single_workshop("machine-learning", skip_scripts=True) is False

    # Restore clean outputs -> passes again
    raw["cells"][3]["execution_count"] = None
    raw["cells"][3]["outputs"] = []
    nb_file.write_text(json.dumps(raw), encoding="utf-8")
    assert verify_workshop.verify_single_workshop("machine-learning", skip_scripts=True) is True

    # 4. --strict-docs detects broken relative link inside .ipynb markdown cell
    _make_clean_ml_notebook(fake_repo / nb_rel, nb_rel, extra_md="\n\n[Broken](missing_target.md)\n")
    assert (
        verify_workshop.verify_single_workshop(
            "machine-learning",
            skip_scripts=True,
            strict_docs=False,
        )
        is True
    )
    assert (
        verify_workshop.verify_single_workshop(
            "machine-learning",
            skip_scripts=True,
            strict_docs=True,
        )
        is False
    )

    # Restore clean notebook and test retired model detection + main() CLI exit codes
    _make_clean_ml_notebook(fake_repo / nb_rel, nb_rel)
    monkeypatch.setattr(sys, "argv", ["verify_workshop.py", "machine-learning", "--skip-scripts", "--strict-docs"])
    assert verify_workshop.main() == 0

    retired_token = "gemini-" + "1.5-pro"
    assert urllib.parse.quote(retired_token) == retired_token
    md_file.write_text(f"# Workshop\n\nModel: `{retired_token}`\n", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["verify_workshop.py", "machine-learning", "--skip-scripts"])
    assert verify_workshop.main() == 1


def test_scaffold_apache_spark_ml_5_badges_us_central1_and_preserve_outputs(tmp_path: Path) -> None:
    skill_dir = resolve_harness_path("skills", "repo-notebook-creator", skip_if_missing=True)
    scaffold_script = skill_dir / "scripts" / "scaffold_notebook.py"
    if not scaffold_script.is_file():
        pytest.skip(f"Missing local skill script: {scaffold_script}")
    spec = importlib.util.spec_from_file_location("scaffold_nb_test", scaffold_script)
    assert spec and spec.loader
    scaf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scaf)

    rel_nb = "workshops/apache-spark-ml/00_setup_and_cloud_lakehouse_compass.ipynb"
    nb_file = tmp_path / rel_nb
    rc = scaf.main(
        [
            "--path",
            str(nb_file),
            "--profile",
            "workshop-gcp",
            "--title",
            "00 — Setup & Cloud Lakehouse Compass",
            "--repo-root",
            str(tmp_path),
        ]
    )
    assert rc == 0

    raw = json.loads(nb_file.read_text(encoding="utf-8"))
    c1_src = "".join(raw["cells"][1]["source"])
    c2_src = "".join(raw["cells"][2]["source"])
    assert "console.cloud.google.com/bigquery/import?url=" in c1_src
    assert c1_src.count("<td") == 5
    assert '"us-central1"' in c2_src
    assert 'BQ_LOCATION = (_dotenv_values.get("BQ_LOCATION") or os.environ.get("BQ_LOCATION") or "US").strip()' in c2_src
    assert 'os.environ["BQ_LOCATION"] = BQ_LOCATION' in c2_src
    assert "google-cloud-spark-connect" in c2_src
    assert "pyiceberg" in c2_src
    assert "xgboost" in c2_src

    # Inject sanitized outputs into Cell 2 & Cell 4 (body code cell), plus a dirty output into Cell 0
    assert raw["cells"][4]["cell_type"] == "code"
    raw["cells"][0]["execution_count"] = 99
    raw["cells"][0]["outputs"] = [{"output_type": "stream", "name": "stdout", "text": ["accidental\n"]}]
    raw["cells"][2]["execution_count"] = 1
    raw["cells"][2]["outputs"] = [{"output_type": "stream", "name": "stdout", "text": ["Environment ready: gcp***ml\n"]}]
    raw["cells"][4]["execution_count"] = 2
    raw["cells"][4]["outputs"] = [{"output_type": "stream", "name": "stdout", "text": ["Spark 4.2 session ok\n"]}]
    nb_file.write_text(json.dumps(raw, indent=1) + "\n", encoding="utf-8")

    # Upgrade directory twice (idempotency + auto output preservation for apache-spark-ml)
    for _ in range(2):
        assert scaf.main(["--upgrade-boilerplate", str(nb_file.parent), "--repo-root", str(tmp_path)]) == 0

    after = json.loads(nb_file.read_text(encoding="utf-8"))
    assert after["cells"][0]["outputs"] == []
    assert after["cells"][0]["execution_count"] is None
    assert after["cells"][2]["execution_count"] == 1
    assert after["cells"][2]["outputs"][0]["text"] == ["Environment ready: gcp***ml\n"]
    assert after["cells"][4]["execution_count"] == 2
    assert after["cells"][4]["outputs"][0]["text"] == ["Spark 4.2 session ok\n"]

    # Verify /usr/bin/python3 CLI invocation re-execs into venv cleanly with 0 __pycache__ in skill dir
    res = subprocess.run(  # noqa: S603, RUF100
        [
            "/usr/bin/python3",
            str(scaffold_script),
            "--upgrade-boilerplate",
            str(nb_file),
            "--repo-root",
            str(tmp_path),
            "--verify",
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert res.returncode == 0, f"{res.stdout}\n{res.stderr}"
    assert list(skill_dir.rglob("__pycache__")) == []


@pytest.mark.parametrize(
    ("snippet", "expect_violation"),
    [
        ('SparkSession.builder.master("local[2]").getOrCreate()\n', True),
        ('SparkSession.builder.setMaster("local[*]").getOrCreate()\n', True),
        ('SparkSession.builder.config("spark.master", "local[*]").getOrCreate()\n', True),
        ('conf = {"spark.master": "local[4]"}\n', True),
        ('import os\nos.environ["SPARK_LOCAL_IP"] = "127.0.0.1"\n', True),
        ("TorchDistributor(num_processes=2)\n", True),
        ("TorchDistributor(2, True)\n", True),
        ("TorchDistributor(2, local_mode=True)\n", True),
        ("DeepspeedTorchDistributor(numGpus=2, nnodes=1)\n", True),
        ("DeepspeedTorchDistributor(numGpus=2, nnodes=1, localMode=True)\n", True),
        (
            (
                "from google.cloud.spark_connect import GoogleSparkSession\n"
                "spark = GoogleSparkSession.builder.getOrCreate()\n"
            ),
            False,
        ),
        ("TorchDistributor(num_processes=2, local_mode=False, use_gpu=True)\n", False),
        ("TorchDistributor(2, False, True)\n", False),
        ("DeepspeedTorchDistributor(numGpus=2, nnodes=1, localMode=False, useGpu=True)\n", False),
        ("DeepspeedTorchDistributor(2, 1, False, True)\n", False),
    ],
)
def test_check_spark_cloud_native_ast_matrix(snippet: str, expect_violation: bool) -> None:
    errs = verify_workshop.check_spark_cloud_native_ast(snippet, "sample.py")
    assert bool(errs) is expect_violation, f"snippet={snippet!r} -> errs={errs}"


def test_verify_workshop_apache_spark_ml_static_offline_and_live_gcp_gates(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    fake_repo = tmp_path / "repo"
    ws_dir = fake_repo / "workshops" / "apache-spark-ml"
    ws_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(["/usr/bin/git", "init", "-q"], cwd=fake_repo, check=True)  # noqa: S603, RUF100

    monkeypatch.setattr(verify_workshop, "REPO_ROOT", fake_repo)
    monkeypatch.setattr(run_workshop_scripts, "REPO_ROOT", fake_repo)
    monkeypatch.setattr(check_notebooks, "REPO_ROOT", fake_repo)

    # Copy retired_models.json so Step 1 works against fake_repo if needed
    for hub, count in [("lectures", 7), ("architectures", 8), ("cheatsheets", 6), ("slides", 3)]:
        hdir = ws_dir / hub
        hdir.mkdir(parents=True, exist_ok=True)
        (hdir / "README.md").write_text(f"# {hub.title()} Index\n", encoding="utf-8")
        for i in range(1, count + 1):
            (hdir / f"{i:02d}_{hub[:-1]}.md").write_text(f"# {hub.title()} {i}\n\nContent.\n", encoding="utf-8")

    (ws_dir / "INSTRUCTOR_GUIDE.md").write_text("# Instructor Guide\n\nPacing & rubric.\n", encoding="utf-8")

    urls = [
        "https://spark.apache.org/docs/latest/ml-guide.html",
        "https://spark.apache.org/docs/latest/ml-pipeline.html",
        "https://spark.apache.org/docs/latest/ml-classification-regression.html",
        "https://spark.apache.org/docs/latest/api/python/reference/pyspark.ml.html",
    ]
    (ws_dir / "data").mkdir(parents=True, exist_ok=True)
    (ws_dir / "data" / "spark_ml_docs_urls.json").write_text(
        json.dumps({"total_unique_urls": len(urls), "urls": urls}, indent=2) + "\n",
        encoding="utf-8",
    )
    (ws_dir / "README.md").write_text(
        f"# Apache Spark ML Workshop\n\nLinks:\n- [Guide]({urls[0]})\n- [Pipeline]({urls[1]})\n",
        encoding="utf-8",
    )

    # Create 25 deep lesson directories (>= 150 lines each) across 6 modules
    lesson_idx = 0
    first_lesson_dir: Path | None = None
    last_lesson_dir: Path | None = None
    for mod in range(1, 7):
        sub_count = 5 if mod == 6 else 4
        for sub in range(1, sub_count + 1):
            lesson_idx += 1
            ldir = ws_dir / f"0{mod}_module_{mod}" / f"0{mod}.{sub}_lesson_{lesson_idx:02d}"
            ldir.mkdir(parents=True, exist_ok=True)
            if first_lesson_dir is None:
                first_lesson_dir = ldir
            last_lesson_dir = ldir
            body_lines = [f"# Lesson 0{mod}.{sub} — Distributed Spark ML\n", "\n"] + [
                f"Concept detail line {ln}: Managed Spark Connect & BigLake Iceberg.\n" for ln in range(1, 155)
            ]
            (ldir / "README.md").write_text("".join(body_lines), encoding="utf-8")

    assert first_lesson_dir is not None and last_lesson_dir is not None
    nb_rel = first_lesson_dir.relative_to(fake_repo).as_posix() + "/lab.ipynb"
    nb_path = _make_spark_5badge_notebook(
        first_lesson_dir / "lab.ipynb",
        nb_rel,
        executed=True,
        extra_md=f"\n\nRefs: [Classification]({urls[2]}) and [API]({urls[3]}).\n",
    )

    # Create cloud scripts + excluded helper/infra dirs + offline pytest suite
    (first_lesson_dir / "demo.py").write_text(
        'import os\nassert "_".join(("SPARK", "LOCAL", "IP")) not in os.environ\nprint("demo ok")\n',
        encoding="utf-8",
    )
    (first_lesson_dir / "solution.py").write_text('print("solution ok")\n', encoding="utf-8")
    (first_lesson_dir / "exercise.py").write_text('raise NotImplementedError("TODO student")\n', encoding="utf-8")
    (last_lesson_dir / "grade.py").write_text('print("SCORE: 100/100")\n', encoding="utf-8")

    (ws_dir / "spark_ml_lab").mkdir(parents=True, exist_ok=True)
    (ws_dir / "spark_ml_lab" / "helper.py").write_text("raise SystemExit(99)\n", encoding="utf-8")
    (ws_dir / "infra").mkdir(parents=True, exist_ok=True)
    (ws_dir / "infra" / "bootstrap.py").write_text("raise SystemExit(99)\n", encoding="utf-8")

    (ws_dir / "tests").mkdir(parents=True, exist_ok=True)
    (ws_dir / "tests" / "test_offline.py").write_text(
        'def test_offline_helpers() -> None:\n    # Note: "local[*]" string inside tests/ is allowed\n    assert len("local[*]") == 8\n',
        encoding="utf-8",
    )

    # 1. Verify script discovery excludes spark_ml_lab/ and infra/ and includes grade.py
    discovered = run_workshop_scripts.discover_scripts(ws_dir)
    discovered_names = sorted(p.name for p, _, _ in discovered)
    assert discovered_names == ["demo.py", "exercise.py", "grade.py", "solution.py"]

    # 2. Offline default mode passes (runs AST/bytecode compile + offline pytest without launching scripts)
    assert verify_workshop.verify_single_workshop("apache-spark-ml", strict_docs=True, live_gcp=False) is True

    # 3. Live GCP mode passes (requires executed outputs + executes demo/solution/grade/exercise without SPARK_LOCAL_IP)
    monkeypatch.setenv("SPARK_LOCAL_IP", "127.0.0.1")
    assert (
        verify_workshop.verify_single_workshop("apache-spark-ml", strict_docs=True, live_gcp=True, workers=2) is True
    )

    # 4. Unexecuted notebook passes offline default, fails --live-gcp
    _make_spark_5badge_notebook(
        nb_path,
        nb_rel,
        executed=False,
        extra_md=f"\n\nRefs: [Classification]({urls[2]}) and [API]({urls[3]}).\n",
    )
    assert verify_workshop.verify_single_workshop("apache-spark-ml", skip_scripts=True, live_gcp=False) is True
    assert verify_workshop.verify_single_workshop("apache-spark-ml", skip_scripts=True, live_gcp=True) is False
    _make_spark_5badge_notebook(
        nb_path,
        nb_rel,
        executed=True,
        extra_md=f"\n\nRefs: [Classification]({urls[2]}) and [API]({urls[3]}).\n",
    )

    # 5. Negative checks: cheatsheets count (README.md excluded), INSTRUCTOR_GUIDE, README <150 lines, missing URL, local[*]
    cs_sixth = ws_dir / "cheatsheets" / "06_cheatsheet.md"
    cs_text = cs_sixth.read_text(encoding="utf-8")
    cs_sixth.unlink()
    assert verify_workshop.verify_single_workshop("apache-spark-ml", skip_scripts=True) is False
    cs_sixth.write_text(cs_text, encoding="utf-8")

    ig = ws_dir / "INSTRUCTOR_GUIDE.md"
    ig_text = ig.read_text(encoding="utf-8")
    ig.unlink()
    assert verify_workshop.verify_single_workshop("apache-spark-ml", skip_scripts=True) is False
    ig.write_text(ig_text, encoding="utf-8")

    short_rm = first_lesson_dir / "README.md"
    orig_rm = short_rm.read_text(encoding="utf-8")
    short_rm.write_text("# Too Short\n\nOnly 3 lines.\n", encoding="utf-8")
    assert verify_workshop.verify_single_workshop("apache-spark-ml", skip_scripts=True) is False
    short_rm.write_text(orig_rm, encoding="utf-8")

    (ws_dir / "data" / "spark_ml_docs_urls.json").write_text(
        json.dumps({"urls": [*urls, "https://spark.apache.org/docs/latest/ml-tuning.html"]}),
        encoding="utf-8",
    )
    assert verify_workshop.verify_single_workshop("apache-spark-ml", skip_scripts=True) is False
    (ws_dir / "data" / "spark_ml_docs_urls.json").write_text(json.dumps({"urls": urls}), encoding="utf-8")

    (first_lesson_dir / "demo.py").write_text('SparkSession.builder.master("local[*]")\n', encoding="utf-8")
    assert verify_workshop.verify_single_workshop("apache-spark-ml", skip_scripts=True) is False
    (first_lesson_dir / "demo.py").write_text('print("demo ok")\n', encoding="utf-8")
    assert verify_workshop.verify_single_workshop("apache-spark-ml", skip_scripts=True) is True

    # 5b. Static governance guards inside verify_single_workshop (uv.lock ignored; Google LLC, .goog, and prose tallies rejected)
    (ws_dir / "uv.lock").write_text('registry = "http://airlock-proxy.' + 'uplink.goog:999/wheels"\n', encoding="utf-8")
    assert verify_workshop.verify_single_workshop("apache-spark-ml", skip_scripts=True) is True

    for bad_py in (
        "# Copyright 2026 " + "Google LLC\nprint('demo ok')\n",
        "# http://airlock-proxy." + "uplink.goog:999\nprint('demo ok')\n",
    ):
        (first_lesson_dir / "demo.py").write_text(bad_py, encoding="utf-8")
        assert verify_workshop.verify_single_workshop("apache-spark-ml", skip_scripts=True) is False
    (first_lesson_dir / "demo.py").write_text('print("demo ok")\n', encoding="utf-8")

    short_rm.write_text(orig_rm + "\nMapped (308/" + "308 URLs).\n", encoding="utf-8")
    assert verify_workshop.verify_single_workshop("apache-spark-ml", skip_scripts=True) is False
    short_rm.write_text(orig_rm + "\nUnlinked formula $k = 60$ fails Gate 4 math guard.\n", encoding="utf-8")
    assert verify_workshop.verify_single_workshop("apache-spark-ml", skip_scripts=True) is False
    short_rm.write_text(orig_rm, encoding="utf-8")
    assert verify_workshop.verify_single_workshop("apache-spark-ml", skip_scripts=True) is True

    # 6. CLI --all / positional 'all' + /usr/bin/python3 --help
    visited: list[str] = []
    monkeypatch.setattr(verify_workshop, "verify_single_workshop", lambda w, **_kw: visited.append(w) or True)
    assert verify_workshop.main(["--all", "--skip-scripts"]) == 0
    assert visited == verify_workshop.WORKSHOP_NAMES

    help_res = subprocess.run(  # noqa: S603, RUF100
        ["/usr/bin/python3", str(REAL_REPO_ROOT / "tools" / "verify_workshop.py"), "--help"],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert help_res.returncode == 0
    assert "--live-gcp" in help_res.stdout
    assert "--all" in help_res.stdout


@pytest.mark.parametrize(
    ("snippet", "expect_violation"),
    [
        ('SparkSession.builder.remote("local[*]").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://localhost:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote(url="sc://127.0.0.1:15002").getOrCreate()\n', True),
        ('SparkSession.builder.config("spark.remote", "local[2]").getOrCreate()\n', True),
        ('SparkSession.builder.config(key="spark.remote", value="sc://localhost:15002").getOrCreate()\n', True),
        ('SparkContext("local[*]", "demo")\n', True),
        ('from pyspark import SparkContext as SC\nSC("local[2]")\n', True),
        ('SparkSession.builder.config(key="spark.master", value="local[2]").getOrCreate()\n', True),
        ('SparkConf().set(key="spark.master", value="local[*]")\n', True),
        ('SparkConf().setMaster(value="local[2]")\n', True),
        ('SparkConf().setAll([("spark.app.name", "x"), ("spark.master", "local[*]")])\n', True),
        ('SparkConf().setAll(pairs=[("spark.remote", "sc://localhost:15002")])\n', True),
        ('n = 4\nSparkSession.builder.master(f"local[{n}]").getOrCreate()\n', True),
        ('h = "10.0.0.1"\nSparkSession.builder.master(f"spark://{h}:7077").getOrCreate()\n', True),
        ('SparkSession.builder.master("spark://10.0.0.1:7077").getOrCreate()\n', True),
        ('SparkSession.builder.master("mesos://10.0.0.1:5050").getOrCreate()\n', True),
        ('SparkSession.builder.master("k8s://https://10.0.0.1:443").getOrCreate()\n', True),
        ('from pyspark.ml.torch.distributor import TorchDistributor as TD\nTD(num_processes=2)\n', True),
        (
            (
                "from pyspark.ml.deepspeed.deepspeed_distributor import DeepspeedTorchDistributor as DTD\n"
                "DTD(numGpus=2, nnodes=1)\n"
            ),
            True,
        ),
        (
            (
                "from pyspark.ml.torch.distributor import TorchDistributor as TD\n"
                "TD(num_processes=2, local_mode=False, use_gpu=True)\n"
            ),
            False,
        ),
        (
            (
                "from pyspark.ml.deepspeed.deepspeed_distributor import DeepspeedTorchDistributor as DTD\n"
                "DTD(numGpus=2, nnodes=1, localMode=False, useGpu=True)\n"
            ),
            False,
        ),
        ('SparkSession.builder.config("spark." + "master", "local[*]").getOrCreate()\n', True),
        ('SparkSession.builder.config("SPARK.MASTER", "local[*]").getOrCreate()\n', True),
        ('SparkSession.builder.config("SPARK:SPARK.MASTER", "local[2]").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://127.0.1.1:15002").getOrCreate()\n', True),
        ('SparkSession.builder.config("spark." + "remote", "sc://127.0.1.1:15002").getOrCreate()\n', True),
        ('base = {}\nconf = {**base, "SPARK.MASTER": "local[2]"}\n', True),
        ("SparkContext.getOrCreate()\n", False),
    ],
)
def test_check_spark_cloud_native_ast_hardened_vectors(snippet: str, expect_violation: bool) -> None:
    errs = verify_workshop.check_spark_cloud_native_ast(snippet, "sample_hardened.py")
    assert bool(errs) is expect_violation, f"snippet={snippet!r} -> errs={errs}"


@pytest.mark.parametrize(
    ("snippet", "expect_violation"),
    [
        ('import os\nos.environ["SPARK_REMOTE"] = "local[*]"\n', True),
        ('import os\nos.environ["SPARK_REMOTE"] = "sc://127.0.1.1:15002"\n', True),
        ('import os\nos.environ["SPARK_" + "REMOTE"] = "sc://localhost:15002"\n', True),
        ('from os import environ as env\nenv["SPARK_REMOTE"] = "local[*]"\n', True),
        ('import os\nos.environ["MASTER"] = "local[*]"\n', True),
        ('import os\nos.environ["MASTER"] = "yarn"\n', True),
        ('import os\nos.environ["SPARK_" + "LOCAL_IP"] = "127.0.0.1"\n', True),
        ("import os\nos.environ[f\"SPARK_{'LOCAL_IP'}\"] = '127.0.0.1'\n", True),
        ('import os\nos.environ.setdefault("SPARK_REMOTE", "local[2]")\n', True),
        ('import os\nos.environ.update({"SPARK_REMOTE": "sc://[::]:15002"})\n', True),
        ('import os\nos.environ.update([("MASTER", "k8s://https://10.0.0.1")])\n', True),
        ('import os\nos.environ.update(SPARK_REMOTE="local[*]")\n', True),
        ('import os\nos.environ |= {"SPARK_REMOTE": "sc://[::1]:15002"}\n', True),
        ('import os\nos.putenv("SPARK_REMOTE", "local[*]")\n', True),
        ('from os import putenv\nputenv("SPARK_MASTER", "local[4]")\n', True),
        ('monkeypatch.setenv("SPARK_REMOTE", "sc://[::ffff:127.0.0.1]:15002")\n', True),
        ('SparkSession.builder.remote("sc://[::]:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://[::1]:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://[::ffff:127.0.0.1]:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://[::ffff:0.0.0.0]:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://[0:0:0:0:0:0:0:1]:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://[0:0:0:0:0:0:0:0]:15002").getOrCreate()\n', True),
        ('SparkSession.builder.master("yarn").getOrCreate()\n', True),
        ('SparkSession.builder.master("yarn-cluster").getOrCreate()\n', True),
        ('conf = dict([("spark.master", "local[*]"), ("spark.app.name", "demo")])\n', True),
        ('conf = dict([("dataproc:spark.remote", "sc://[::]:15002")])\n', True),
        ('conf = dict(zip(["spark.remote"], ["local[2]"]))\n', True),
        ('conf = dict(spark_remote="local[*]")\n', True),
        ('SparkSession.builder.config(map={"spark.remote": "local[*]"}).getOrCreate()\n', True),
        ('SparkSession.builder.configs({"spark.master": "local[2]"}).getOrCreate()\n', True),
        ('import os\nos.environ["SPARK_REMOTE"] = "sc://us-central1-dataproc.googleapis.com:443"\n', False),
        ('import os\nassert "_".join(("SPARK", "LOCAL", "IP")) not in os.environ\n', False),
        ('conf = dict([("spark.sql.shuffle.partitions", "200")])\n', False),
    ],
)
def test_check_spark_cloud_native_ast_env_ipv6_and_dict_pairs(
    snippet: str,
    expect_violation: bool,
) -> None:
    errs = verify_workshop.check_spark_cloud_native_ast(snippet, "sample_r5.py")
    assert bool(errs) is expect_violation, f"snippet={snippet!r} -> errs={errs}"


@pytest.mark.parametrize(
    ("snippet", "expect_violation"),
    [
        ('SparkSession.builder.remote("sc://[::0]:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://[0::1]:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://[0:0::1]:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://[::0001]:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://[0:0:0:0:0:0:7f00:1]:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://[::ffff:7f00:1]:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://[::ffff:7f00:0001]:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://[::ffff:0:0]:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://[::1%eth0]:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://[2002:7f00:1::1]:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://2130706433:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://0x7f000001:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://0o17700000001:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://0177.0.0.1:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://017700000001:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://127.1:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://127.0.1:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://0:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://0x0:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://localhost.:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://sub.localhost:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://[2001:0000:4136:e378:8000:63bf:80ff:fffe]:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://[2001:0000:7f00:0001:0000:0000:ebe0:ef0e]:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://[2001:0000:4136:e378:8000:63bf:ffff:ffff]:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://[::ffff:0:127.0.0.1]:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://[::ffff:0:0.0.0.0]:15002").getOrCreate()\n', True),
        ('SparkSession.builder.remote("sc://[::ffff:0:7f00:1]:15002").getOrCreate()\n', True),
        ('port = 15002\nSparkSession.builder.remote(f"sc://[::0]:{port}").getOrCreate()\n', True),
        ('port = 15002\nSparkSession.builder.remote(f"sc://2130706433:{port}").getOrCreate()\n', True),
        ('import os\nos.environ.__setitem__("SPARK_REMOTE", "local[*]")\n', True),
        ('import os\nos.environ.__setitem__(key="SPARK_REMOTE", value="sc://[::0]:15002")\n', True),
        ('import os\nos.environ.__setitem__("SPARK_" + "LOCAL_IP", "127.0.0.1")\n', True),
        ('from os import environ as env\nenv.__setitem__("MASTER", "yarn")\n', True),
        ('SparkSession.builder.remote("sc://us-central1-dataproc.googleapis.com:443").getOrCreate()\n', False),
        ('SparkSession.builder.remote("sc://localhost.example.com:15002").getOrCreate()\n', False),
        ('SparkSession.builder.remote("sc://localhost-spark.corp.example.com:15002").getOrCreate()\n', False),
        ('c = "my-s8s"\nSparkSession.builder.remote(f"sc://{c}.dataproc.googleapis.com:443").getOrCreate()\n', False),
        ('env = "prod"\nSparkSession.builder.remote(f"sc://0{env}-dataproc.googleapis.com:443").getOrCreate()\n', False),
        ('SparkSession.builder.remote("sc://[2001:4860:4860::8888]:443").getOrCreate()\n', False),
        ('SparkSession.builder.remote("sc://[2001:0000:4136:e378:8000:63bf:ebe0:ef0e]:15002").getOrCreate()\n', False),
        ('SparkSession.builder.remote("sc://[::ffff:0:10.0.0.1]:15002").getOrCreate()\n', False),
    ],
)
def test_check_spark_cloud_native_ast_rfc4291_inet_aton_and_setitem(
    snippet: str,
    expect_violation: bool,
) -> None:
    errs = verify_workshop.check_spark_cloud_native_ast(snippet, "sample_r6.py")
    assert bool(errs) is expect_violation, f"snippet={snippet!r} -> errs={errs}"


def test_adv_d2_ast_whitespace_control_char_remote_master_evasion() -> None:
    """Tier 5 Adversarial Defect D2: check_spark_cloud_native_ast must match runtime whitespace/control-char stripping."""
    evasion_snippets = [
        'spark = SparkSession.builder.remote("sc://localhost :15002").getOrCreate()',
        'spark = SparkSession.builder.remote("sc://[ ::1 ]:15002").getOrCreate()',
        'spark = SparkSession.builder.master("loc\\x00al[*]").getOrCreate()',
        'spark = SparkSession.builder.config("spark.master", "ya\\x00rn").getOrCreate()',
    ]
    for code in evasion_snippets:
        errs = verify_workshop.check_spark_cloud_native_ast(code, "adv_evasion.py")
        assert errs, f"Expected AST validator to reject {code!r}, got 0 errors"


def test_adv_run_workshop_scripts_resolve_discover_and_run_one(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Tier 5 White-Box Gap G2: Exercise resolve_workshop_python and run_one statuses in tools/run_workshop_scripts.py."""
    rws = run_workshop_scripts

    ws_dir = tmp_path / "workshops" / "demo-ws"
    lesson_dir = ws_dir / "01-intro"
    lesson_dir.mkdir(parents=True)

    s_pass = lesson_dir / "demo.py"
    s_pass.write_text(
        'import warnings\nwarnings.warn("old_api is deprecated", DeprecationWarning)\nprint("ok")\n',
        encoding="utf-8",
    )
    s_stub = lesson_dir / "exercise.py"
    s_stub.write_text('raise NotImplementedError("TODO student")\n', encoding="utf-8")
    s_noweb = lesson_dir / "agent_noweb.py"
    s_noweb.write_text('print("⚠️ Falling back to mock mode")\n', encoding="utf-8")

    monkeypatch.setattr(rws, "REPO_ROOT", tmp_path)
    py_bin = rws.resolve_workshop_python(ws_dir)
    assert Path(py_bin).exists()

    res_pass = rws.run_one(py_bin, s_pass, [], allow_not_implemented=False, timeout_sec=10)
    assert res_pass["status"] == "PASS"
    assert len(res_pass["deprecation_warnings"]) >= 1

    res_stub = rws.run_one(py_bin, s_stub, [], allow_not_implemented=True, timeout_sec=10)
    assert res_stub["status"] == "EXERCISE_STUB"

    res_noweb = rws.run_one(py_bin, s_noweb, [], allow_not_implemented=False, timeout_sec=10)
    assert res_noweb["status"] == "FAIL"

    # Verify SPARK_ML_LAB_LEDGER_PATH ephemeral isolation and cleanup on apache-spark-ml scripts
    monkeypatch.delenv("SPARK_ML_LAB_LEDGER_PATH", raising=False)
    spark_script = tmp_path / "workshops" / "apache-spark-ml" / "01-intro" / "demo.py"
    spark_script.parent.mkdir(parents=True, exist_ok=True)
    spark_script.write_text(
        'import os, pathlib\n'
        'lp = pathlib.Path(os.environ["SPARK_ML_LAB_LEDGER_PATH"])\n'
        'lp.write_text("{}", encoding="utf-8")\n'
        'pathlib.Path(f"{lp}.lock").write_text("", encoding="utf-8")\n'
        'print(lp)\n',
        encoding="utf-8",
    )
    res_spark = rws.run_one(py_bin, spark_script, [], allow_not_implemented=False, timeout_sec=10)
    assert res_spark["status"] == "PASS"

    def fake_timeout_run(*_args: object, **_kwargs: object) -> object:
        raise subprocess.TimeoutExpired(cmd="python", timeout=1)

    monkeypatch.setattr(rws.subprocess, "run", fake_timeout_run)
    res_to = rws.run_one(py_bin, spark_script, [], allow_not_implemented=False, timeout_sec=1)
    assert res_to["status"] == "TIMEOUT"


def test_adv_verify_workshop_and_run_workshop_scripts_all_families_and_cli_branches(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Tier 5 White-Box Coverage: Exercise verify_single_workshop families, run_workshop_scripts discovery, and CLI main()."""
    fake_repo = tmp_path / "repo"
    (fake_repo / "workshops").mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(verify_workshop, "REPO_ROOT", fake_repo)
    monkeypatch.setattr(run_workshop_scripts, "REPO_ROOT", fake_repo)

    # 1. resolve_workshop_python fallback chain (workshop .venv -> shared .venv)
    ws_custom = fake_repo / "workshops" / "custom-ws"
    ws_venv_py = ws_custom / ".venv" / "bin" / "python"
    ws_venv_py.parent.mkdir(parents=True, exist_ok=True)
    ws_venv_py.write_text("#!/bin/sh\n", encoding="utf-8")
    assert run_workshop_scripts.resolve_workshop_python(ws_custom) == str(ws_venv_py)
    ws_venv_py.unlink()
    shared_venv_py = fake_repo / "workshops" / ".venv" / "bin" / "python"
    shared_venv_py.parent.mkdir(parents=True, exist_ok=True)
    shared_venv_py.write_text("#!/bin/sh\n", encoding="utf-8")
    assert run_workshop_scripts.resolve_workshop_python(ws_custom) == str(shared_venv_py)
    shared_venv_py.unlink()

    # 2. discover_scripts across bigquery-graph, machine-learning, google-adk-beginner, model-armor
    for wname, fnames in [
        ("bigquery-graph", ["demo.py", "solution.py", "exercise.py"]),
        ("machine-learning", ["demo.py", "solution.py", "exercise.py", "exercise_and_solution.py"]),
        ("google-adk-beginner", ["agent_noweb.py", "demo.py", "solution.py", "exercise.py", "verify_environment.py"]),
        ("model-armor", ["demo.py", "solution.py", "grade.py", "exercise.py"]),
    ]:
        ldir = fake_repo / "workshops" / wname / "01_lesson"
        ldir.mkdir(parents=True, exist_ok=True)
        for fn in fnames:
            (ldir / fn).write_text('print("ok")\n', encoding="utf-8")
        monkeypatch.setattr(
            run_workshop_scripts.subprocess,
            "check_output",
            lambda *_a, _w=wname, _fns=fnames, **_kw: "\n".join(
                f"workshops/{_w}/01_lesson/{fn}" for fn in _fns
            ),
        )
        items = run_workshop_scripts.discover_scripts(fake_repo / "workshops" / wname)
        assert len(items) == len(fnames)

    # 3. run_workshop_scripts.main() with --json-report (PASS and FAIL exit codes)
    report_file = tmp_path / "rws_report.json"
    monkeypatch.setattr(
        run_workshop_scripts,
        "run_workshop",
        lambda w, **_kw: {
            "workshop": w,
            "python": sys.executable,
            "total_scripts": 1,
            "counts": {"PASS": 1, "EXERCISE_STUB": 0, "FAIL": 0, "TIMEOUT": 0},
            "lesson_deprecation_warnings": 0,
            "results": [
                {
                    "script": f"workshops/{w}/01_lesson/demo.py",
                    "args": [],
                    "status": "PASS",
                    "returncode": 0,
                    "elapsed_sec": 0.01,
                    "deprecation_warnings": [],
                    "output_tail": "",
                }
            ],
        },
    )
    monkeypatch.setattr(
        sys,
        "argv",
        ["run_workshop_scripts.py", "--workshop", "machine-learning", "--json-report", str(report_file)],
    )
    assert run_workshop_scripts.main() == 0
    assert json.loads(report_file.read_text(encoding="utf-8"))["workshop"] == "machine-learning"

    monkeypatch.setattr(
        run_workshop_scripts,
        "run_workshop",
        lambda w, **_kw: {
            "workshop": w,
            "python": sys.executable,
            "total_scripts": 1,
            "counts": {"PASS": 0, "EXERCISE_STUB": 0, "FAIL": 1, "TIMEOUT": 0},
            "lesson_deprecation_warnings": 0,
            "results": [
                {
                    "script": f"workshops/{w}/01_lesson/demo.py",
                    "args": [],
                    "status": "FAIL",
                    "returncode": 1,
                    "elapsed_sec": 0.01,
                    "deprecation_warnings": [],
                    "output_tail": "boom",
                }
            ],
        },
    )
    assert run_workshop_scripts.main() == 1

    # 4. verify_single_workshop across bigquery-ai-ml-bigframes, bigquery-graph, agent-platform-mlops,
    #    ai-native-harness-engineering, model-armor, and google-adk-intermediate
    bq_ws = fake_repo / "workshops" / "bigquery-ai-ml-bigframes"
    u_bq = "https://docs.cloud.google.com/bigquery/docs/introduction"
    bq_tracked = _populate_minimal_bq_ai_workshop(fake_repo, bq_ws, urls=[u_bq])
    monkeypatch.setattr(
        verify_workshop.subprocess,
        "check_output",
        lambda *_a, **_kw: "\n".join(bq_tracked) + "\n",
    )
    assert verify_workshop.verify_single_workshop("bigquery-ai-ml-bigframes", skip_scripts=True) is True

    g_ws = fake_repo / "workshops" / "bigquery-graph"
    (g_ws / "data").mkdir(parents=True, exist_ok=True)
    g_name = "_".join(("graph", "notebook" + "lm", "urls.json"))
    u_g = "https://docs.cloud.google.com/bigquery/docs/graph-overview"
    (g_ws / "data" / g_name).write_text(json.dumps({"urls": [u_g]}), encoding="utf-8")
    (g_ws / "README.md").write_text(f"# Graph\n\n{u_g}\n", encoding="utf-8")
    monkeypatch.setattr(
        verify_workshop.subprocess,
        "check_output",
        lambda *_a, **_kw: "workshops/bigquery-graph/README.md\n",
    )
    assert verify_workshop.verify_single_workshop("bigquery-graph", skip_scripts=True) is True

    for hub_ws_name, counts in [
        ("agent-platform-mlops", [("architectures", 6), ("cheatsheets", 5), ("lectures", 6), ("slides", 2)]),
        ("ai-native-harness-engineering", [("architectures", 6), ("cheatsheets", 6), ("lectures", 6), ("slides", 2)]),
    ]:
        h_ws = fake_repo / "workshops" / hub_ws_name
        for hub, cnt in counts:
            (h_ws / hub).mkdir(parents=True, exist_ok=True)
            for idx in range(cnt):
                (h_ws / hub / f"{idx:02d}.md").write_text("# Doc\n", encoding="utf-8")
        (h_ws / "README.md").write_text("# Hub\n", encoding="utf-8")
        monkeypatch.setattr(
            verify_workshop.subprocess,
            "check_output",
            lambda *_a, _w=hub_ws_name, **_kw: f"workshops/{_w}/README.md\n",
        )
        assert verify_workshop.verify_single_workshop(hub_ws_name, skip_scripts=True) is True

    ma_ws = fake_repo / "workshops" / "model-armor"
    (ma_ws / "data").mkdir(parents=True, exist_ok=True)
    u_ma = "https://docs.cloud.google.com/model-armor/overview"
    (ma_ws / "data" / "model_armor_docs_urls.json").write_text(json.dumps({"urls": [u_ma]}), encoding="utf-8")
    for hub, cnt in [("architectures", 6), ("cheatsheets", 5), ("lectures", 6), ("slides", 3)]:
        (ma_ws / hub).mkdir(parents=True, exist_ok=True)
        for idx in range(cnt):
            (ma_ws / hub / f"{idx:02d}.md").write_text("# Doc\n", encoding="utf-8")
    (ma_ws / "README.md").write_text(f"# MA\n\n{u_ma}\n", encoding="utf-8")
    monkeypatch.setattr(
        verify_workshop.subprocess,
        "check_output",
        lambda *_a, **_kw: "workshops/model-armor/README.md\n",
    )
    assert verify_workshop.verify_single_workshop("model-armor", skip_scripts=True) is True


class TestVerifyWorkshopStaticGuards(unittest.TestCase):
    """Unittest-discoverable suite verifying Personal Copyright, Internal .goog, and Prose URL Tally guards."""

    def test_static_guards_reject_google_llc_airlock_goog_and_url_tallies_while_ignoring_uv_lock(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            py_file = tdir / "demo.py"
            md_file = tdir / "README.md"
            lock_file = tdir / "uv.lock"

            bad_copy = "Copyright 2026 " + "Google LLC"
            bad_goog = "airlock-proxy." + "uplink.goog"
            bad_corp = "moma." + "corp"
            bad_sme = "internal " + "Google SME"
            bad_tally_1 = "(308/" + "308 URLs)"
            bad_tally_2 = "(`110` URLs)"

            # 1. Clean files + dirty uv.lock -> 0 errors
            py_file.write_text("# Copyright 2026 Eri Santos\nprint('ok')\n", encoding="utf-8")
            md_file.write_text("# Workshop\n\nMalicious URIs (`256-URL Limit`) and `256-URL cap`.\n", encoding="utf-8")
            lock_file.write_text(f'registry = "http://{bad_goog}:999/simple"\n', encoding="utf-8")
            self.assertEqual(
                verify_workshop.check_workshop_static_guards([py_file, md_file, lock_file]),
                [],
            )

            # 2. Personal Copyright Guard violation
            py_file.write_text(f"# {bad_copy}\n", encoding="utf-8")
            errs_copy = verify_workshop.check_workshop_static_guards([py_file])
            self.assertEqual(len(errs_copy), 1)
            self.assertIn("Personal Copyright Guard violation", errs_copy[0])

            # 3. Internal Corporate Marker & .goog Guard violations
            for marker in (bad_goog, bad_corp, bad_sme):
                py_file.write_text(f"# ref: {marker}\n", encoding="utf-8")
                errs_corp = verify_workshop.check_workshop_static_guards([py_file])
                self.assertEqual(len(errs_corp), 1)
                self.assertIn("Internal Corporate Marker & .goog Guard violation", errs_corp[0])

            # 4. Prose URL Tally Guard violations
            for tally in (bad_tally_1, bad_tally_2, "(`1` Canonical URL)", "complete `110`-URL catalog"):
                md_file.write_text(f"# Heading {tally}\n", encoding="utf-8")
                errs_tally = verify_workshop.check_workshop_static_guards([md_file])
                self.assertEqual(len(errs_tally), 1)
                self.assertIn("Prose URL Tally Guard violation", errs_tally[0])

    def _write_spark_lesson_readme(self, repo_root: Path, body: str) -> Path:
        learning_dir = repo_root / "learning" / "00-math-for-ai"
        learning_dir.mkdir(parents=True, exist_ok=True)
        (learning_dir / "05_linear_algebra_for_embeddings.ipynb").write_text("{}\n", encoding="utf-8")
        (learning_dir / "concept_index.md").write_text("# Concept Index\n", encoding="utf-8")
        lesson_rm = (
            repo_root
            / "workshops"
            / "apache-spark-ml"
            / "06_multimodal_genai_and_embeddings"
            / "06.2_multimodal_embeddings_and_hybrid_ml"
            / "README.md"
        )
        lesson_rm.parent.mkdir(parents=True, exist_ok=True)
        lesson_rm.write_text(body, encoding="utf-8")
        return lesson_rm

    def test_spark_math_guard_passes_intuition_first_lesson_within_budgets_with_learning_link(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = Path(tmp)
            display_blocks = "\n\n".join(f"$$y_{i} = a_{i} x + b_{i}$$" for i in range(1, 5))
            heavy_ops = [f"$\\frac{{a_{i}}}{{b_{i}}}$" for i in range(1, 14)]
            heavy_long = "$x_1 + x_2 + x_3 + x_4 + x_5 + x_6 + x_7$"
            light_inline = "with $k = 60$ and $d = 768$"
            body = (
                "# Lesson 06.2 — Reciprocal Rank Fusion\n\n"
                "## 🧠 Intuition First\n\n"
                f"{display_blocks}\n\n"
                f"Operational terms: {' '.join([*heavy_ops, heavy_long])} {light_inline}.\n\n"
                "- **Go deeper:** [Linear algebra](../../../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb) · "
                "[Concept Index](../../../../learning/00-math-for-ai/concept_index.md#als-wr-and-implicit-feedback)\n"
            )
            rm = self._write_spark_lesson_readme(repo_root, body)
            self.assertEqual(verify_workshop.SPARK_LESSON_DISPLAY_MATH_BUDGET, 4)
            self.assertEqual(verify_workshop.SPARK_LESSON_HEAVY_INLINE_BUDGET, 14)
            self.assertEqual(verify_workshop.count_spark_markdown_math(body), (4, 16, 14))
            self.assertEqual(verify_workshop.check_spark_math_intuition_guards([rm]), [])
            self.assertEqual(
                verify_workshop.check_spark_math_intuition_guards(repo_root / "workshops" / "apache-spark-ml"),
                [],
            )

    def test_spark_math_guard_rejects_display_math_budget_violation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = Path(tmp)
            five_blocks = "\n\n".join(f"$$z_{i} = w_{i}^T x + b_{i}$$" for i in range(1, 6))
            body = (
                "# Over Display Ceiling\n\n"
                f"{five_blocks}\n\n"
                "- **Go deeper:** [Concept Index](../../../../learning/00-math-for-ai/concept_index.md)\n"
            )
            rm = self._write_spark_lesson_readme(repo_root, body)
            errs = verify_workshop.check_spark_math_intuition_guards([rm])
            self.assertEqual(len(errs), 1)
            self.assertIn("Spark ML math intuition guard violation", errs[0])
            self.assertIn("5 display math blocks exceeds budget 4", errs[0])
            self.assertIn(str(rm), errs[0])

    def test_spark_math_guard_rejects_heavy_inline_math_budget_violation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = Path(tmp)
            fourteen_ops = [f"$\\sum_{{i=1}}^{{n}} x_{{i,{k}}}$" for k in range(1, 15)]
            fifteenth_long = "$a_1 + a_2 + a_3 + a_4 + a_5 + a_6 + a_7$"
            body = (
                "# Over Heavy Inline Ceiling\n\n"
                "$$L(w) = \\Vert Xw - y \\Vert_2^2$$\n\n"
                + " ".join([*fourteen_ops, fifteenth_long])
                + "\n\n- **Go deeper:** [Embeddings](../../../../learning/00-math-for-ai/05_linear_algebra_for_embeddings.ipynb)\n"
            )
            rm = self._write_spark_lesson_readme(repo_root, body)
            errs = verify_workshop.check_spark_math_intuition_guards([rm])
            self.assertEqual(len(errs), 1)
            self.assertIn("Spark ML math intuition guard violation", errs[0])
            self.assertIn("15 heavy inline math spans exceeds budget 14", errs[0])
            self.assertIn(str(rm), errs[0])

    def test_spark_math_guard_requires_relative_learning_link_when_math_present_and_passes_zero_math(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = Path(tmp)
            pure_infra = self._write_spark_lesson_readme(
                repo_root,
                "# Lesson 07.3 — MCP Server & Pure Infrastructure\n\nZero math formulas and zero learning links.\n",
            )
            self.assertEqual(verify_workshop.check_spark_math_intuition_guards([pure_infra]), [])

            inline_unlinked = self._write_spark_lesson_readme(
                repo_root,
                "# Inline Formula Without Relative Link\n\n"
                "Uses $k = 60$ with only an external "
                "[GitHub](https://github.com/ersantosnet/gcp-ai-engineering/blob/main/learning/00-math-for-ai/concept_index.md) URL "
                "and wrong-depth [Bad](../../../learning/00-math-for-ai/concept_index.md) link.\n",
            )
            errs_inline = verify_workshop.check_spark_math_intuition_guards([inline_unlinked])
            self.assertEqual(len(errs_inline), 1)
            self.assertIn("found 0 display and 1 inline math formula(s) without a relative link into learning/", errs_inline[0])

            display_unlinked = self._write_spark_lesson_readme(
                repo_root,
                "# Display Formula Without Relative Link\n\n$$\\text{RRF}(d) = \\frac{1}{60 + r}$$\n\n"
                "Sibling workshop [ML](../../../machine-learning/README.md) and image "
                "![diagram](../../../../learning/00-math-for-ai/fig.png) do not count as hyperlinks into learning/.\n",
            )
            errs_display = verify_workshop.check_spark_math_intuition_guards([display_unlinked])
            self.assertEqual(len(errs_display), 1)
            self.assertIn("found 1 display and 0 inline math formula(s) without a relative link into learning/", errs_display[0])

            broken_target = self._write_spark_lesson_readme(
                repo_root,
                "# Broken Learning Target\n\nUses $k = 60$ with nonexistent "
                "[Dead Link](../../../../learning/00-math-for-ai/does_not_exist_99.ipynb).\n",
            )
            errs_broken = verify_workshop.check_spark_math_intuition_guards([broken_target])
            self.assertEqual(len(errs_broken), 1)
            self.assertIn("without a relative link into learning/", errs_broken[0])

            for non_spark_slug in ("bigquery-graph", "machine-learning"):
                ns_rm = (
                    repo_root
                    / "workshops"
                    / non_spark_slug
                    / "01_mod"
                    / "01.1_lesson"
                    / "README.md"
                )
                ns_rm.parent.mkdir(parents=True, exist_ok=True)
                ns_rm.write_text(
                    "# Non-Spark Lesson\n\n"
                    + "\n\n".join(f"$$y_{i} = x_{i}$$" for i in range(6))
                    + "\n",
                    encoding="utf-8",
                )
                self.assertEqual(
                    verify_workshop.check_spark_math_intuition_guards(repo_root / "workshops" / non_spark_slug),
                    [],
                )
                self.assertEqual(verify_workshop.check_spark_math_intuition_guards([ns_rm]), [])

            standalone_html_linked = Path(tmp) / "standalone_README.md"
            standalone_html_linked.write_text(
                "# Standalone Lesson\n\nWith $k = 60$ and "
                '<a href="../../../../learning/00-math-for-ai/concept_index.md">Concept Index</a>.\n',
                encoding="utf-8",
            )
            self.assertEqual(verify_workshop.check_spark_math_intuition_guards(standalone_html_linked), [])

    def test_spark_math_guard_strips_fenced_code_blocks_and_inline_code_spans(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = Path(tmp)
            fenced_formulas = "\n".join(f"# $$E_{i} = \\sum_{{j=1}}^{{n}} \\frac{{x_j}}{{y_j}}$$" for i in range(8))
            inline_code_heavy = " ".join(f"`$\\frac{{u_{i}}}{{v_{i}}}$`" for i in range(20))
            body = (
                "# Code Snippets Only (Zero Prose Math, Zero Learning Links)\n\n"
                f"Inline code tokens like `$x_i$`, `` `$$\\sum_{{i=1}}^n x_i$$` ``, and {inline_code_heavy} must not count.\n"
                "<!-- HTML comment $$a + b$$ and $\\frac{1}{2}$ -->\n\n"
                "```python\n"
                f"{fenced_formulas}\n"
                'price_msg = f"Cost is ${cost:.2f} vs ${budget:.2f}"\n'
                "rrf_score = sum(1.0 / (k + r) for r in ranks)\n"
                "```\n\n"
                "- **Python intuition:**\n"
                "  ~~~sql\n"
                "  SELECT $$raw_dollar_quoted$$ AS txt, $1 AS param;\n"
                "  ~~~\n"
            )
            rm = self._write_spark_lesson_readme(repo_root, body)
            self.assertEqual(verify_workshop.count_spark_markdown_math(body), (0, 0, 0))
            self.assertEqual(verify_workshop.check_spark_math_intuition_guards([rm]), [])

    def test_spark_math_guard_strips_escaped_currency_dollars_without_requiring_learning_link(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo_root = Path(tmp)
            body = (
                "# Lesson 03.3 — Cloud FinOps & Autotuning Cost Table\n\n"
                "| Tier | Hourly Rate | Monthly Estimate | Annual Cap |\n"
                "| :--- | :---: | :---: | :---: |\n"
                "| Spot Autotuned | \\$0.08 | \\$120 | \\$1,500 |\n"
                "| On-Demand Baseline | \\$0.24 | \\$360 | \\$4,320 |\n\n"
                "Switching from \\$1,500 to \\$120 at \\$0.08/DCU-hr (or \\$\\$ literals and <span>$</span>50) "
                "requires zero math links.\n"
            )
            rm = self._write_spark_lesson_readme(repo_root, body)
            self.assertEqual(verify_workshop.count_spark_markdown_math(body), (0, 0, 0))
            self.assertEqual(verify_workshop.check_spark_math_intuition_guards([rm]), [])


def test_repo_workshop_creator_scaffold_script_dry_run_and_generation(tmp_path: Path) -> None:
    scaffold_ws = resolve_harness_path(
        "skills", "repo-workshop-creator", "scripts", "scaffold_workshop.py", skip_if_missing=True
    )
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}

    # 1. Dry-run manifest check
    dry_res = subprocess.run(  # noqa: S603, RUF100
        [
            sys.executable,
            str(scaffold_ws),
            "--slug",
            "sample-workshop",
            "--title",
            "Sample Cloud Workshop",
            "--lab-package",
            "sample_lab",
            "--badge-tier",
            "4",
            "--modules",
            "01_core:Core Foundations",
            "--dry-run",
        ],
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
        check=False,
    )
    assert dry_res.returncode == 0, f"{dry_res.stdout}\n{dry_res.stderr}"
    manifest = json.loads(dry_res.stdout)
    assert manifest["slug"] == "sample-workshop"
    assert manifest["lab_package"] == "sample_lab"
    assert manifest["lesson_count"] == 2
    assert "01_core/01.1_architecture_and_concepts/README.md" in manifest["files"]

    # 2. Full generation into isolated tmp_path & static guard compliance
    gen_res = subprocess.run(  # noqa: S603, RUF100
        [
            sys.executable,
            str(scaffold_ws),
            "--slug",
            "sample-workshop",
            "--title",
            "Sample Cloud Workshop",
            "--lab-package",
            "sample_lab",
            "--badge-tier",
            "4",
            "--modules",
            "01_core:Core Foundations",
            "--output-root",
            str(tmp_path),
        ],
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
        check=False,
    )
    assert gen_res.returncode == 0, f"{gen_res.stdout}\n{gen_res.stderr}"
    ws_root = tmp_path / "sample-workshop"
    lesson_rm = ws_root / "01_core" / "01.1_architecture_and_concepts" / "README.md"
    assert len(lesson_rm.read_text(encoding="utf-8").splitlines()) >= 150
    all_gen = sorted(p for p in ws_root.rglob("*") if p.is_file())
    assert verify_workshop.check_workshop_static_guards(all_gen) == []
    assert list(scaffold_ws.parent.parent.rglob("__pycache__")) == []


def test_jetski_permissions_template_excludes_destructive_git_rm_commands() -> None:
    perm_file = REAL_REPO_ROOT.parent / "gcp-ai-engineering-harness" / "jetski_permissions.json"
    if not perm_file.is_file():
        pytest.skip("Private harness repo not present in clone")
    doc = json.loads(perm_file.read_text(encoding="utf-8"))
    allow_rules: list[str] = doc["permissions"]["allow"]
    assert any("sync_harness.py)" in r for r in allow_rules)
    assert "command(git commit)" in allow_rules
    assert "command(git push)" in allow_rules
    for forbidden in ("git rm", "git reset", "git clean", "git restore"):
        assert not any(forbidden in r for r in allow_rules), f"Found forbidden rule containing {forbidden!r}"


def test_knowledge_catalog_conversational_ai_registered_and_structure_guard(tmp_path: Path) -> None:
    assert "knowledge-catalog-conversational-ai" in verify_workshop.WORKSHOP_NAMES
    empty_ws = tmp_path / "knowledge-catalog-conversational-ai"
    empty_ws.mkdir(parents=True, exist_ok=True)
    errs = verify_workshop.check_kc_ai_workshop_structure(empty_ws, [])
    assert errs, "Empty knowledge-catalog-conversational-ai tree must fail structure guard"


def test_root_gitignore_service_account_patterns_and_benign_json() -> None:
    if not (REAL_REPO_ROOT / ".git").exists():
        pytest.skip("Repository .git metadata not present in archive export")

    positive_paths = [
        "sa.json",
        "SA.JSON",
        "workshops/demo/data/sa.json",
        "prod-sa.json",
        "prod_sa.json",
        "prod.sa.json",
        "prod-sa.JSON",
        "prod-SA.json",
        "sa-key.json",
        "sa_key.json",
        "sa.key.json",
        "sa-prod.json",
        "sa_prod.json",
        "sa1.json",
        "SA-prod.JSON",
        "prod_sa-2026.json",
        "gcp-sa2.json",
        "my-sa-key.json",
        "mysa-key.json",
        "mysa_key.json",
        "mysa.key.json",
        "sakey.json",
        "my-sakey.json",
        "SAKEY.JSON",
        "mysa-cred.json",
        "mysa_cred.json",
        "mysa.cred.json",
        "sacreds.json",
        "my-sacreds.json",
        "SACREDS.JSON",
        "serviceaccount.json",
        "SERVICEACCOUNT.JSON",
        "service_account.json",
        "service-account.json",
        "service.account.json",
        "Service_Account.json",
        "Service-Account.json",
        "SERVICE_ACCOUNT.json",
        "SERVICE-ACCOUNT.json",
        "SERVICE-ACCOUNT-key.json",
        "SERVICE-ACCOUNT.JSON",
        "credentials.json",
        "application_default_credentials.json",
        "client_secrets.json",
    ]
    benign_paths = [
        "workshops/knowledge-catalog-conversational-ai/data/glossary_seed.json",
        "workshops/knowledge-catalog-conversational-ai/data/connector_specs/sap_bdc_csn_delta_sharing.json",
        "sample_data.json",
        "usage_stats.json",
        "sales_report.json",
        "messages.json",
        "sacred_text.json",
        "rsa_public.json",
        "transaction.json",
        "dataset_info.json",
        "550e8400-e29b-41d4-a716-446655440000.json",
        "snapshot-202612081530.json",
    ]
    assert len(set(positive_paths)) == 44
    assert len(set(benign_paths)) == 12

    pos_res = subprocess.run(  # noqa: S603, RUF100
        [verify_workshop.GIT_BIN, "check-ignore", "--no-index", "--stdin"],
        input="\n".join(positive_paths) + "\n",
        cwd=REAL_REPO_ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    assert pos_res.returncode == 0, f"stderr={pos_res.stderr}"
    ignored_pos = {line.strip() for line in pos_res.stdout.splitlines() if line.strip()}
    missing_pos = sorted(set(positive_paths) - ignored_pos)
    assert missing_pos == [], f"Expected all 44 credential filenames ignored; missed: {missing_pos}"

    neg_res = subprocess.run(  # noqa: S603, RUF100
        [verify_workshop.GIT_BIN, "check-ignore", "--no-index", "--stdin"],
        input="\n".join(benign_paths) + "\n",
        cwd=REAL_REPO_ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    ignored_neg = [line.strip() for line in neg_res.stdout.splitlines() if line.strip()]
    assert neg_res.returncode == 1 and ignored_neg == [], (
        f"Benign JSON filenames were unexpectedly ignored: {ignored_neg}"
    )


def test_check_workshop_ignored_data_fixtures_root_vs_local(tmp_path: Path) -> None:
    # Non-git directory returns [] cleanly
    plain_repo = tmp_path / "archive_export"
    plain_ws = plain_repo / "workshops" / "demo"
    (plain_ws / "data").mkdir(parents=True)
    (plain_ws / "data" / "sa.json").write_text("{}\n", encoding="utf-8")
    assert verify_workshop.check_workshop_ignored_data_fixtures(plain_ws, plain_repo) == []

    # Synthetic git repo
    repo = tmp_path / "git_repo"
    ws = repo / "workshops" / "demo"
    (ws / "data" / "generated").mkdir(parents=True)
    (ws / "data" / "__pycache__").mkdir(parents=True)
    subprocess.run([verify_workshop.GIT_BIN, "init", "-q"], cwd=repo, check=True)  # noqa: S603, RUF100

    (repo / ".gitignore").write_text(
        "__pycache__/\n*.pyc\n.DS_Store\n*.ignored.json\n[sS][aA].[jJ][sS][oO][nN]\n",
        encoding="utf-8",
    )
    (ws / ".gitignore").write_text("data/generated/\n", encoding="utf-8")

    # Workshop-local .gitignore rule + OS/bytecode noise must pass
    (ws / "data" / "generated" / "out.csv").write_text("col\n1\n", encoding="utf-8")
    (ws / "data" / "__pycache__" / "cache.pyc").write_bytes(b"\x00\x01")
    (ws / "data" / "stray.pyc").write_bytes(b"\x00\x01")
    (ws / "data" / ".DS_Store").write_bytes(b"\x00")
    assert verify_workshop.check_workshop_ignored_data_fixtures(ws, repo) == []

    # Root-ignored benign fixture triggers safe accidental-ignore error
    benign_ignored = ws / "data" / "seed.ignored.json"
    benign_ignored.write_text('{"fixture": "benign"}\n', encoding="utf-8")
    benign_errs = verify_workshop.check_workshop_ignored_data_fixtures(ws, repo)
    assert len(benign_errs) == 1
    assert "CRITICAL SECURITY" not in benign_errs[0]
    assert "root .gitignore" in benign_errs[0]
    assert "git add -f" in benign_errs[0]
    benign_ignored.unlink()

    # Root-ignored synthetic SA-key JSON triggers critical SECURITY delete-only error
    sa_type_key = "ty" + "pe"
    sa_type_val = "service" + "_account"
    sa_pkid_key = "private" + "_key_id"
    sa_file = ws / "data" / "sa.json"
    sa_file.write_text(
        json.dumps({sa_type_key: sa_type_val, sa_pkid_key: "synthetic-key-id-0001"}) + "\n",
        encoding="utf-8",
    )
    sec_errs = verify_workshop.check_workshop_ignored_data_fixtures(ws, repo)
    assert len(sec_errs) == 1
    assert "CRITICAL SECURITY" in sec_errs[0]
    assert "Delete/remove" in sec_errs[0]
    assert "NEVER" in sec_errs[0]


def test_find_credential_content_violations_json_ipynb_and_pem(tmp_path: Path) -> None:
    sa_type_key = "ty" + "pe"
    sa_type_val = "service" + "_account"
    sa_pk_key = "private" + "_key"
    sa_pkid_key = "private" + "_key_id"
    pem_header = "-----" + "BEGIN RSA PRIVATE KEY" + "-----"
    pem_generic = "-----" + "BEGIN PRIVATE KEY" + "-----"

    # 1. Synthetic .json SA key payload (top-level and nested)
    sa_json = tmp_path / "arbitrary_name.json"
    sa_json.write_text(
        json.dumps({"nested": [{sa_type_key: sa_type_val, sa_pkid_key: "abc123"}]}) + "\n",
        encoding="utf-8",
    )
    json_errs = verify_workshop.find_credential_content_violations(sa_json, repo_root=tmp_path)
    assert len(json_errs) == 1
    assert "service-account" in json_errs[0]

    # 2. Synthetic .ipynb containing JSON-escaped SA key in cell output
    nb_path = tmp_path / "leaked_output.ipynb"
    leaked_line = json.dumps({sa_type_key: sa_type_val, sa_pk_key: "synthetic-redacted-body"})
    nb_doc = {
        "cells": [
            {
                "cell_type": "code",
                "source": ["print('check')\n"],
                "outputs": [{"output_type": "stream", "name": "stdout", "text": [leaked_line + "\n"]}],
            }
        ],
        "metadata": {},
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    nb_path.write_text(json.dumps(nb_doc, indent=1) + "\n", encoding="utf-8")
    assert r"\"service_account\"" in nb_path.read_text(encoding="utf-8")
    nb_errs = verify_workshop.find_credential_content_violations(nb_path, repo_root=tmp_path)
    assert len(nb_errs) == 1
    assert "service-account" in nb_errs[0]

    # 3. Dynamically constructed PEM header in .py and .md
    py_file = tmp_path / "snippet.py"
    py_file.write_text(f'KEY_BLOCK = "{pem_header}\\n..."\n', encoding="utf-8")
    md_file = tmp_path / "notes.md"
    md_file.write_text(f"# Notes\n\n```\n{pem_generic}\n```\n", encoding="utf-8")
    assert verify_workshop.find_credential_content_violations(py_file, repo_root=tmp_path)
    assert verify_workshop.find_credential_content_violations(md_file, repo_root=tmp_path)

    # 4. RULE_E_PEM_ALLOWLIST allows PEM header only, NEVER SA key payload
    allowlisted = (
        tmp_path / "workshops" / "gcp-lakehouse-architecture" / "tests" / "test_security_redteam.py"
    )
    allowlisted.parent.mkdir(parents=True)
    allowlisted.write_text(f'pem = "{pem_generic}" * 10\n', encoding="utf-8")
    assert verify_workshop.find_credential_content_violations(allowlisted, repo_root=tmp_path) == []

    allowlisted.write_text(
        f'pem = "{pem_generic}"\nblob = {json.dumps(leaked_line)}\n',
        encoding="utf-8",
    )
    allow_errs = verify_workshop.find_credential_content_violations(allowlisted, repo_root=tmp_path)
    assert len(allow_errs) == 1
    assert "service-account" in allow_errs[0]

    # 5. Real workshop fixtures pass cleanly
    for rel_fixture in (
        "workshops/knowledge-catalog-conversational-ai/data/glossary_seed.json",
        "workshops/knowledge-catalog-conversational-ai/data/connector_specs/sap_bdc_csn_delta_sharing.json",
    ):
        fixture_path = REAL_REPO_ROOT / rel_fixture
        assert fixture_path.is_file(), f"Missing expected fixture: {fixture_path}"
        assert (
            verify_workshop.find_credential_content_violations(
                fixture_path, repo_root=REAL_REPO_ROOT
            )
            == []
        )


load_tests = make_unittest_loader(__file__)


