"""Unit tests for tools/verify_workshop.py (G5 / adv_09)."""

from __future__ import annotations

import json
import sys
import urllib.parse
from pathlib import Path

import nbformat
import pytest
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

from tools import verify_workshop

AUTHOR_LINE = "**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)"
LICENSE_SOURCE = (
    "# @title Copyright & License (click to expand)\n"
    "# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)\n"
    "#\n"
    '# Licensed under the Apache License, Version 2.0 (the "License");\n'
    "#     https://www.apache.org/licenses/LICENSE-2.0"
)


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
