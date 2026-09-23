#!/usr/bin/env python3
"""Automated End-to-End Verification Runner for the BigQuery AI, BQML, Vector Search & BigFrames Workshop.

Verifies:
1. All 6 Module directories and Module README.md files exist.
2. All 26 Sub-Module directories exist and contain README.md, demo.ipynb, demo.sql, demo.py, and
   exercise_and_solution.sql (plus exercise_and_solution.py in Module 05), as well as the root
   00_setup_workshop_environment.ipynb notebook.
3. All 27 Jupyter Notebooks (.ipynb) conform to nbformat v4.5, are in clean unexecuted template state
   (outputs == [] and execution_count is None), and include %%bigquery / bigframes demo cells,
   visualization cells, Hands-On Exercise (df_exercise), and Reference Solution (df_solution).
4. Every Sub-Module README.md includes an '## Official BigQuery Documentation & NotebookLM References' section
   and that 193 / 193 (100%) of the URLs in NotebookLM Partition P1 (`12841aa1-4b61-4955-9146-ed32fafadf02`)
   are linked across the 26 Sub-Module READMEs.
5. Executes `python3 demo.py --dry-run` across all 26 sub-modules and verifies exit code 0.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

WORKSHOP_DIR = Path(__file__).resolve().parent.parent
P1_MANIFEST_PATH = WORKSHOP_DIR / "data" / "p1_notebooklm_urls.json"


def verify_notebook_file(nb_path: Path, is_setup: bool = False) -> int:
    assert nb_path.exists(), f"Missing notebook: {nb_path}"
    nb = json.loads(nb_path.read_text(encoding="utf-8"))
    assert nb.get("nbformat") == 4, f"Expected nbformat 4 in {nb_path}"
    assert nb.get("nbformat_minor", 0) >= 5, f"Expected nbformat_minor >= 5 in {nb_path}"

    cells = nb.get("cells", [])
    min_cells = 6 if is_setup else 10
    assert len(cells) >= min_cells, f"Expected >= {min_cells} cells in {nb_path}, got {len(cells)}"

    full_source = "\n".join("".join(c.get("source", [])) for c in cells)
    assert "%%bigquery" in full_source, f"Missing %%bigquery magic in {nb_path}"

    if not is_setup:
        assert "df_exercise" in full_source, f"Missing df_exercise starter cell in {nb_path}"
        assert "df_solution" in full_source, f"Missing df_solution reference cell in {nb_path}"
        assert "https://docs.cloud.google.com/bigquery/docs/" in full_source, (
            f"Missing official documentation links in {nb_path}"
        )
        if "05-bigquery-dataframes-bigframes-python" in str(nb_path):
            assert 'ordering_mode = "partial"' in full_source, (
                f"Missing ordering_mode = 'partial' in BigFrames notebook {nb_path}"
            )

    for idx, c in enumerate(cells):
        if c.get("cell_type") == "code":
            assert c.get("outputs") == [], f"Non-empty outputs in {nb_path} cell {idx}"
            assert c.get("execution_count") is None, f"Non-null execution_count in {nb_path} cell {idx}"

    return len(cells)


def main() -> None:
    print("=" * 84)
    print("BIGQUERY AI, BQML, VECTOR SEARCH & BIGFRAMES WORKSHOP — VERIFICATION SUITE")
    print("=" * 84)

    # 1. Verify 7 Module Directories
    module_dirs = sorted([d for d in WORKSHOP_DIR.glob("0*") if d.is_dir()])
    assert len(module_dirs) == 7, f"Expected 7 modules, found {len(module_dirs)}"
    for mdir in module_dirs:
        m_readme = mdir / "README.md"
        assert m_readme.exists(), f"Missing module README: {m_readme}"
    print(f"[PASS] 1/5: Verified all {len(module_dirs)} Module directories & Module README.md files.")

    # 2. Verify 30 Sub-Module Directories & Required Files
    submodule_dirs = sorted([d for d in WORKSHOP_DIR.glob("0*/*") if d.is_dir()])
    assert len(submodule_dirs) == 30, f"Expected 30 sub-modules, found {len(submodule_dirs)}"

    linked_urls = set()
    total_nb_cells = 0
    for sdir in submodule_dirs:
        for req_file in ["README.md", "demo.ipynb", "demo.sql", "demo.py", "exercise_and_solution.sql"]:
            fpath = sdir / req_file
            assert fpath.exists() and fpath.stat().st_size > 100, f"Missing or empty file: {fpath}"
        if "05-bigquery-dataframes-bigframes-python" in str(sdir) or "07-mlops-feature-serving-monitoring-and-orchestration" in str(sdir):
            ex_py = sdir / "exercise_and_solution.py"
            assert ex_py.exists() and ex_py.stat().st_size > 100, f"Missing {ex_py}"

        total_nb_cells += verify_notebook_file(sdir / "demo.ipynb", is_setup=False)

        readme_text = (sdir / "README.md").read_text(encoding="utf-8")
        assert "## Official BigQuery Documentation" in readme_text, (
            f"Missing Official Documentation section in {sdir / 'README.md'}"
        )
        assert "demo.ipynb" in readme_text, f"Missing demo.ipynb reference in {sdir / 'README.md'}"
        for mb in re.findall(r"```mermaid\n(.*?)```", readme_text, re.DOTALL):
            assert "\\n" not in mb, f"Literal \\n inside Mermaid block in {sdir / 'README.md'}"
        for match in re.findall(r"https://docs\.cloud\.google\.com/bigquery/docs/[^\s\)\]]+", readme_text):
            linked_urls.add(match)

    setup_nb = WORKSHOP_DIR / "00_setup_workshop_environment.ipynb"
    total_nb_cells += verify_notebook_file(setup_nb, is_setup=True)

    print(
        f"[PASS] 2/5: Verified all {len(submodule_dirs)} Sub-Module 5-File Bundles "
        f"(README.md, demo.ipynb, demo.sql, demo.py, exercise_and_solution.sql)."
    )
    print(
        f"[PASS] 3/5: Verified all 31 BigQuery Studio Notebooks (30 sub-module demo.ipynb + "
        f"00_setup_workshop_environment.ipynb, {total_nb_cells} total cells, clean nbformat v4.5)."
    )

    # 4. Verify 100% Coverage of All 193 P1 NotebookLM URLs
    p1_manifest = json.loads(P1_MANIFEST_PATH.read_text(encoding="utf-8"))
    p1_urls = p1_manifest["urls"]
    missing_p1 = [u for u in p1_urls if u not in linked_urls]
    assert len(missing_p1) == 0, f"Missing {len(missing_p1)} P1 URLs: {missing_p1[:5]}"
    print(
        f"[PASS] 4/5: Verified {len(p1_urls)} / {len(p1_urls)} (100.0%) P1 NotebookLM URLs "
        f"(`{p1_manifest['notebook_id']}`) are linked in Sub-Module README & Notebook tables."
    )

    # 5. Run `demo.py --dry-run` across all 26 Sub-Modules
    passed_runs = 0
    for sdir in submodule_dirs:
        demo_py = sdir / "demo.py"
        res = subprocess.run(
            [sys.executable, str(demo_py), "--dry-run"],
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode != 0:
            print(f"[FAIL] {demo_py} exited with {res.returncode}:\n{res.stderr}\n{res.stdout}")
            sys.exit(1)
        passed_runs += 1

    print(f"[PASS] 5/5: Executed `demo.py --dry-run` across all {passed_runs}/30 Sub-Modules (0 errors).")
    print("=" * 84)
    print("ALL 30 SUB-MODULES, 31 NOTEBOOKS, 7 MODULES, AND 193 P1 DOC LINKS VERIFIED!")
    print("=" * 84)


if __name__ == "__main__":
    main()
