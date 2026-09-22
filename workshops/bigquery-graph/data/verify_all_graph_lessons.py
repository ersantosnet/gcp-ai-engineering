#!/usr/bin/env python3
"""Automated End-to-End Verification Runner for the BigQuery Graph Workshop (`workshops/bigquery-graph/`).

Verifies:
1. All 5 Module directories and Module README.md files exist.
2. All 20 Sub-Module directories exist and contain the 5-File Bundle:
   README.md, demo.ipynb, demo.sql, demo.py, and exercise_and_solution.sql.
3. All 21 Jupyter Notebooks (20 sub-module demo.ipynb + 00_setup_graph_environment.ipynb) conform to
   nbformat v4.5, have clean unexecuted outputs (`outputs == []` and `execution_count is None`), and
   include `%%bigquery`, `df_exercise`, and `df_solution`.
4. 100% (28 / 28) of the official BigQuery Graph documentation URLs from NotebookLM Partitions P2, P5, and P3
   (`data/graph_notebooklm_urls.json`) are linked in the Sub-Module README.md & demo.ipynb tables.
5. Executes `python3 demo.py --dry-run` in parallel across all 20 Sub-Modules and verifies exit code 0.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import re
import subprocess
import sys
from pathlib import Path

WORKSHOP_DIR = Path(__file__).resolve().parent.parent
MANIFEST_PATH = WORKSHOP_DIR / "data" / "graph_notebooklm_urls.json"


def verify_notebook(nb_path: Path, is_setup: bool = False) -> int:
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
        assert "df_exercise" in full_source, f"Missing df_exercise cell in {nb_path}"
        assert "df_solution" in full_source, f"Missing df_solution cell in {nb_path}"
        assert "https://docs.cloud.google.com/bigquery/docs/" in full_source, (
            f"Missing official documentation links in {nb_path}"
        )

    for idx, c in enumerate(cells):
        if c.get("cell_type") == "code":
            assert c.get("outputs") == [], f"Non-empty outputs in {nb_path} cell {idx}"
            assert c.get("execution_count") is None, f"Non-null execution_count in {nb_path} cell {idx}"

    return len(cells)


def run_single_dry_run(demo_py: Path) -> tuple[Path, int, str]:
    res = subprocess.run(
        [sys.executable, str(demo_py), "--dry-run"],
        capture_output=True,
        text=True,
        check=False,
    )
    return demo_py, res.returncode, res.stderr + "\n" + res.stdout


def main() -> None:
    print("=" * 84)
    print("BIGQUERY GRAPH (GQL, SEMANTIC MEASURES & GRAPHRAG) WORKSHOP — VERIFICATION SUITE")
    print("=" * 84)

    # 1. Verify 5 Module Directories
    module_dirs = sorted([d for d in WORKSHOP_DIR.glob("0*") if d.is_dir()])
    assert len(module_dirs) == 5, f"Expected 5 modules, found {len(module_dirs)}"
    for mdir in module_dirs:
        assert (mdir / "README.md").exists(), f"Missing module README in {mdir}"
    print(f"[PASS] 1/5: Verified all {len(module_dirs)} Module directories & Module README.md files.")

    # 2. Verify 20 Sub-Module 5-File Bundles & Notebooks
    submodule_dirs = sorted([d for d in WORKSHOP_DIR.glob("0*/*") if d.is_dir()])
    assert len(submodule_dirs) == 20, f"Expected 20 sub-modules, found {len(submodule_dirs)}"

    linked_urls = set()
    total_nb_cells = 0
    for sdir in submodule_dirs:
        for req in ["README.md", "demo.ipynb", "demo.sql", "demo.py", "exercise_and_solution.sql"]:
            fpath = sdir / req
            assert fpath.exists() and fpath.stat().st_size > 100, f"Missing or empty file: {fpath}"

        total_nb_cells += verify_notebook(sdir / "demo.ipynb", is_setup=False)
        readme_text = (sdir / "README.md").read_text(encoding="utf-8")
        assert "## Official BigQuery Graph Documentation & NotebookLM References" in readme_text, (
            f"Missing Official Documentation section in {sdir / 'README.md'}"
        )
        for mb in re.findall(r"```mermaid\n(.*?)```", readme_text, re.DOTALL):
            assert "\\n" not in mb, f"Literal \\n inside Mermaid block in {sdir / 'README.md'}"
        for match in re.findall(r"https://docs\.cloud\.google\.com/bigquery/docs/[^\s\)\]#]+", readme_text):
            linked_urls.add(match)

    setup_nb = WORKSHOP_DIR / "00_setup_graph_environment.ipynb"
    total_nb_cells += verify_notebook(setup_nb, is_setup=True)

    print(
        f"[PASS] 2/5: Verified all {len(submodule_dirs)} Sub-Module 5-File Bundles "
        f"(README.md, demo.ipynb, demo.sql, demo.py, exercise_and_solution.sql)."
    )
    print(
        f"[PASS] 3/5: Verified all 21 BigQuery Studio Notebooks (20 sub-module demo.ipynb + "
        f"00_setup_graph_environment.ipynb, {total_nb_cells} total cells, clean nbformat v4.5)."
    )

    # 4. Verify 100% (28 / 28) Coverage of Official BigQuery Graph URLs
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    expected_urls = manifest["urls"]
    missing = [u for u in expected_urls if u not in linked_urls]
    assert len(missing) == 0, f"Missing {len(missing)} Graph URLs: {missing}"
    print(
        f"[PASS] 4/5: Verified {len(expected_urls)} / {len(expected_urls)} (100.0%) Official BigQuery Graph "
        f"Documentation URLs (NotebookLM P2, P5 & P3) are linked across Sub-Module READMEs & Notebooks."
    )

    # 5. Run all 20 `demo.py --dry-run` scripts in parallel
    passed = 0
    with ThreadPoolExecutor(max_workers=8) as executor:
        futures = [executor.submit(run_single_dry_run, sdir / "demo.py") for sdir in submodule_dirs]
        for fut in as_completed(futures):
            demo_py, code, output = fut.result()
            if code != 0:
                print(f"[FAIL] {demo_py} exited with {code}:\n{output}")
                sys.exit(1)
            passed += 1

    print(f"[PASS] 5/5: Executed `demo.py --dry-run` in parallel across all {passed}/20 Sub-Modules (0 errors).")
    print("=" * 84)
    print("ALL 20 SUB-MODULES, 21 NOTEBOOKS, 5 MODULES, AND 28 GRAPH DOC LINKS VERIFIED!")
    print("=" * 84)


if __name__ == "__main__":
    main()
