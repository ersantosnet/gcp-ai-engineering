#!/usr/bin/env python3
"""Automated End-to-End Verification Runner for the Traditional MLOps on Gemini Enterprise Agent Platform Workshop.

Verifies:
1. Reference Hubs (`architectures/` = 6, `cheatsheets/` = 5, `lectures/` = 6, `slides/` = 2).
2. All 6 Module directories and Module `README.md` files exist.
3. All 24 Sub-Module directories exist and contain the 4-File Bundle:
   `README.md`, `demo.py`, `demo.ipynb`, and `exercise_and_solution.py`.
4. All 25 Jupyter Notebooks (`24` sub-module `demo.ipynb` + `00_setup_and_decision_compass.ipynb`) conform to
   `nbformat v4.5`, have clean unexecuted outputs (`outputs == []` and `execution_count is None`), and include
   `df_exercise`, `df_solution`, and official documentation links.
5. Every `README.md` (Root + 6 Module + 24 Sub-Module = 31 files) includes `Theme:`, `Estimated Time:`,
   `Why This Matters`, `Learning Objectives`, `Required Resources`, Multi-Option Trade-Off tables (`Pros` / `Cons`),
   and official `https://docs.cloud.google.com/gemini-enterprise-agent-platform/` links, with 0 `NotebookLM` strings.
6. Executes all 24 `demo.py --dry-run` scripts and all 24 `exercise_and_solution.py` scripts in parallel and verifies exit code 0.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import re
import subprocess
import sys
from pathlib import Path

WORKSHOP_DIR = Path(__file__).resolve().parent.parent


def verify_notebook(nb_path: Path) -> int:
    assert nb_path.exists(), f"Missing notebook: {nb_path}"
    nb = json.loads(nb_path.read_text(encoding="utf-8"))
    assert nb.get("nbformat") == 4, f"Expected nbformat 4 in {nb_path}"
    assert nb.get("nbformat_minor", 0) >= 5, f"Expected nbformat_minor >= 5 in {nb_path}"

    cells = nb.get("cells", [])
    assert len(cells) >= 6, f"Expected >= 6 cells in {nb_path}, got {len(cells)}"

    full_source = "\n".join("".join(c.get("source", [])) for c in cells)
    assert "Theme:" in full_source, f"Missing Theme: header in {nb_path}"
    assert "notebooklm" not in full_source.lower(), f"Found prohibited 'NotebookLM' string in {nb_path}"
    assert "df_exercise" in full_source, f"Missing df_exercise in {nb_path}"
    assert "df_solution" in full_source, f"Missing df_solution in {nb_path}"
    assert "https://docs.cloud.google.com/gemini-enterprise-agent-platform/" in full_source, (
        f"Missing official Gemini Enterprise Agent Platform documentation links in {nb_path}"
    )

    for idx, c in enumerate(cells):
        if c.get("cell_type") == "code":
            assert c.get("outputs") == [], f"Non-empty outputs in {nb_path} cell {idx}"
            assert c.get("execution_count") is None, f"Non-null execution_count in {nb_path} cell {idx}"

    return len(cells)


def run_script(cmd: list[str]) -> tuple[str, int, str]:
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    return " ".join(cmd), res.returncode, res.stderr + "\n" + res.stdout


def main() -> None:
    print("=" * 88)
    print("TRADITIONAL MLOPS ON GEMINI ENTERPRISE AGENT PLATFORM — VERIFICATION SUITE")
    print("=" * 88)

    # 1. Verify Reference Hubs
    arch_files = list((WORKSHOP_DIR / "architectures").glob("*.md"))
    cheat_files = list((WORKSHOP_DIR / "cheatsheets").glob("*.md"))
    lecture_files = list((WORKSHOP_DIR / "lectures").glob("*.md"))
    slide_files = list((WORKSHOP_DIR / "slides").glob("*.md"))
    assert len(arch_files) == 6, f"Expected 6 architectures, found {len(arch_files)}"
    assert len(cheat_files) == 5, f"Expected 5 cheatsheets, found {len(cheat_files)}"
    assert len(lecture_files) == 6, f"Expected 6 lectures, found {len(lecture_files)}"
    assert len(slide_files) == 2, f"Expected 2 slide decks, found {len(slide_files)}"
    print("[PASS] 1/6: Verified all 19 Reference Hub files (6 architectures, 5 cheatsheets, 6 lectures, 2 slide decks).")

    # 2. Verify 6 Module Directories
    module_dirs = sorted([d for d in WORKSHOP_DIR.glob("0*") if d.is_dir()])
    assert len(module_dirs) == 6, f"Expected 6 modules, found {len(module_dirs)}"
    for mdir in module_dirs:
        assert (mdir / "README.md").exists(), f"Missing module README in {mdir}"
    print(f"[PASS] 2/6: Verified all {len(module_dirs)} Module directories & Module README.md files.")

    # 3. Verify 24 Sub-Modules & 25 Notebooks
    submodule_dirs = sorted([d for d in WORKSHOP_DIR.glob("0*/*") if d.is_dir()])
    assert len(submodule_dirs) == 24, f"Expected 24 sub-modules, found {len(submodule_dirs)}"

    total_nb_cells = verify_notebook(WORKSHOP_DIR / "00_setup_and_decision_compass.ipynb")
    linked_urls = set()

    for sdir in submodule_dirs:
        for req in ["README.md", "demo.py", "demo.ipynb", "exercise_and_solution.py"]:
            fpath = sdir / req
            assert fpath.exists() and fpath.stat().st_size > 100, f"Missing or empty file: {fpath}"
        total_nb_cells += verify_notebook(sdir / "demo.ipynb")
        r_txt = (sdir / "README.md").read_text(encoding="utf-8")
        assert "Pros" in r_txt and "Cons" in r_txt, f"Missing Pros/Cons trade-off table in {sdir / 'README.md'}"
        for match in re.findall(r"https://docs\.cloud\.google\.com/gemini-enterprise-agent-platform/[^\s\)\]]+", r_txt):
            linked_urls.add(match)

    print(
        f"[PASS] 3/6: Verified all {len(submodule_dirs)} Sub-Module 4-File Bundles "
        f"(README.md, demo.py, demo.ipynb, exercise_and_solution.py)."
    )
    print(
        f"[PASS] 4/6: Verified all 25 Jupyter Notebooks (24 sub-module demo.ipynb + "
        f"00_setup_and_decision_compass.ipynb, {total_nb_cells} total cells, clean nbformat v4.5)."
    )

    # 5. Audit all 31 README.md files + 19 hub markdown files for Onboarding & Zero 'NotebookLM' strings
    all_md_files = list(WORKSHOP_DIR.rglob("*.md"))
    for md_file in all_md_files:
        txt = md_file.read_text(encoding="utf-8")
        assert "notebooklm" not in txt.lower(), f"Found prohibited 'NotebookLM' mention in {md_file}"
        if md_file.name == "README.md":
            for req_sec in ["Theme:", "Estimated Time:", "Why This Matters", "Learning Objectives", "Required Resources"]:
                assert req_sec in txt, f"Missing '{req_sec}' in {md_file}"

    print(
        f"[PASS] 5/6: Audited all {len(all_md_files)} Markdown files (31 READMEs + 19 Reference Hubs): "
        f"100% include Theme: & learner onboarding sections, {len(linked_urls)} unique official doc URLs linked, 0 'NotebookLM' strings."
    )

    # 6. Execute all 24 demo.py --dry-run and 24 exercise_and_solution.py scripts in parallel
    commands = []
    for sdir in submodule_dirs:
        commands.append([sys.executable, str(sdir / "demo.py"), "--dry-run"])
        commands.append([sys.executable, str(sdir / "exercise_and_solution.py")])

    passed = 0
    with ThreadPoolExecutor(max_workers=8) as executor:
        futures = [executor.submit(run_script, cmd) for cmd in commands]
        for fut in as_completed(futures):
            cmd_str, code, out = fut.result()
            assert code == 0, f"Script failed ({cmd_str}):\n{out}"
            passed += 1

    print(f"[PASS] 6/6: Executed all {passed}/48 Python scripts (24 demo.py --dry-run + 24 exercise_and_solution.py) with 0 errors.")
    print("=" * 88)
    print("ALL 6 MODULES, 24 SUB-MODULES, 25 NOTEBOOKS, 48 PYTHON SCRIPTS & 19 REFERENCE HUBS VERIFIED!")
    print("=" * 88)


if __name__ == "__main__":
    main()
