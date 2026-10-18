#!/usr/bin/env python3
"""Jupyter Notebook Hygiene & Syntax Validator (`tools/check_notebooks.py`).

Checks:
1. Valid JSON structure with `nbformat == 4` and `nbformat_minor >= 4`.
2. Clean unexecuted code cells (`outputs == []` and `execution_count is None`).
3. Zero `NotebookLM` strings in student-facing `workshops/` notebooks.
4. Valid Python AST syntax in non-magic Python code cells.
"""

from __future__ import annotations

import argparse
import ast
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def strip_ipython_magics(code: str) -> str | None:
    """Return Python source with line magics stripped, or None if cell is a non-Python cell magic (e.g. %%bigquery)."""
    lines = code.splitlines()
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("%%"):
            return None
        break

    cleaned_lines: list[str] = []
    for line in lines:
        s = line.lstrip()
        if s.startswith(("%", "!")):
            cleaned_lines.append("# " + line)
        else:
            cleaned_lines.append(line)
    return "\n".join(cleaned_lines)


def check_notebook_file(nb_path: Path, require_clean_outputs: bool = True) -> list[str]:
    if not nb_path.exists():
        return [f"{nb_path}: File does not exist"]
    errors: list[str] = []
    try:
        nb = json.loads(nb_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return [f"{nb_path}: Invalid JSON: {exc}"]

    if nb.get("nbformat") != 4:
        errors.append(f"{nb_path}: Expected nbformat 4, got {nb.get('nbformat')}")
    if nb.get("nbformat_minor", 0) < 4:
        errors.append(f"{nb_path}: Expected nbformat_minor >= 4, got {nb.get('nbformat_minor')}")

    cells = nb.get("cells", [])
    if len(cells) < 4:
        errors.append(f"{nb_path}: Expected >= 4 cells, got {len(cells)}")

    full_source = "\n".join("".join(c.get("source", [])) for c in cells)
    if "workshops/" in str(nb_path).replace("\\", "/") and "notebooklm" in full_source.lower():
        errors.append(f"{nb_path}: Found prohibited 'NotebookLM' string in notebook")

    for idx, cell in enumerate(cells):
        if cell.get("cell_type") == "code":
            if require_clean_outputs:
                if cell.get("outputs"):
                    errors.append(f"{nb_path}: Non-empty outputs in code cell {idx}")
                if cell.get("execution_count") is not None:
                    errors.append(f"{nb_path}: Non-null execution_count in code cell {idx}")
            src = "".join(cell.get("source", []))
            py_src = strip_ipython_magics(src)
            if py_src is not None and py_src.strip():
                try:
                    ast.parse(py_src, filename=f"{nb_path}#cell-{idx}")
                except SyntaxError as exc:
                    errors.append(f"{nb_path}: SyntaxError in code cell {idx}: {exc}")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Jupyter Notebooks across workshops.")
    parser.add_argument("files", nargs="*", help="Explicit .ipynb files to check (defaults to git ls-files 'workshops/**/*.ipynb')")
    parser.add_argument("--workshop", type=str, default=None, help="Scope check to a single workshop name or path")
    parser.add_argument("--allow-outputs", action="store_true", help="Do not fail on non-empty cell outputs")
    args = parser.parse_args()

    if args.files:
        targets = [Path(f) for f in args.files]
    else:
        if args.workshop:
            wpath = args.workshop if args.workshop.startswith("workshops/") else f"workshops/{args.workshop}"
            out = subprocess.check_output(
                ["git", "ls-files", "--cached", "--others", "--exclude-standard", wpath],
                cwd=REPO_ROOT,
                text=True,
            ).splitlines()
        else:
            out = subprocess.check_output(
                ["git", "ls-files", "--cached", "--others", "--exclude-standard", "workshops"],
                cwd=REPO_ROOT,
                text=True,
            ).splitlines()
        targets = [REPO_ROOT / f for f in out if f.endswith(".ipynb") and (REPO_ROOT / f).exists()]

    all_errors: list[str] = []
    for t in targets:
        all_errors.extend(check_notebook_file(t, require_clean_outputs=not args.allow_outputs))

    if all_errors:
        for err in all_errors:
            print(f"ERROR: {err}", file=sys.stderr)
        print(f"\nFAILED: {len(all_errors)} notebook error(s) across {len(targets)} notebooks.", file=sys.stderr)
        return 1

    print(f"OK: Verified {len(targets)} notebooks with 0 errors.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
