#!/usr/bin/env python3
"""Jupyter Notebook Hygiene, Boilerplate & Syntax Validator (`tools/check_notebooks.py`).

Checks:
1. Valid JSON structure with `nbformat == 4`, `nbformat_minor >= 4`, and `>= 4` cells.
2. Valid unique `id` fields on all cells when `nbformat_minor >= 5` (zero `MissingIDFieldWarning`).
3. `Cell 0` (`code`): `tags` includes `"license"`, `cellView == "form"`, comment-only Apache-2.0 text
   starting with `# @title Copyright & License (click to expand)` + `Eri Santos` + LinkedIn URL.
4. `Cell 1` (`markdown`): contains `# ` H1 (allowing optional pre-H1 breadcrumbs), non-floating `<table>` launch badge bar targeting
   `ersantosnet/gcp-ai-engineering` (`main`) at exact repo-relative path with expected workshop badge
   tier (`5` / `4` / `2`), and **exactly one** clickable `**Author:** [Eri Santos](...)` attribution.
5. `Cell 2` (`code`): `tags` includes `"setup"`.
6. Clean unexecuted code cells (`outputs == []` and `execution_count is None`) when required.
7. Zero `NotebookLM` strings (case-insensitive) in student-facing `workshops/` notebooks.
8. Valid Python AST + bytecode compilation (`compile()`) in non-magic Python code cells and zero unguarded `__file__` loads.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import shutil
import subprocess
import sys
import urllib.parse
import warnings
from collections.abc import Sequence
from pathlib import Path

import nbformat

REPO_ROOT = Path(__file__).resolve().parent.parent
GIT_BIN = shutil.which("git") or "/usr/bin/git"

AUTHOR_NAME = "Eri Santos"
AUTHOR_LINKEDIN = "https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/"
AUTHOR_MARKDOWN = f"**Author:** [{AUTHOR_NAME}]({AUTHOR_LINKEDIN})"
DEFAULT_REPO_SLUG = "ersantosnet/gcp-ai-engineering"
DEFAULT_BRANCH = "main"

CELL_ID_RE = re.compile(r"^[a-zA-Z0-9-_]{1,64}$")
FLOATING_TABLE_RE = re.compile(r"<table\b[^>]*\balign\s*=", re.IGNORECASE)
FIRST_TABLE_RE = re.compile(r"<table\b[^>]*>.*?</table>", re.DOTALL | re.IGNORECASE)
TABLE_HREF_RE = re.compile(r'<a\b[^>]*?\bhref=["\']([^"\']+)["\']', re.IGNORECASE)
ASSIGN_BANG_RE = re.compile(r"^(\s*[a-zA-Z_]\w*(?:\s*,\s*[a-zA-Z_]\w*)*\s*=\s*)!(?!=)(.*)$")
LINE_MAGIC_RE = re.compile(r"^%(?:%|[a-zA-Z_])")
PYTHON_CELL_MAGICS = frozenset({"%%time", "%%timeit", "%%capture", "%%python", "%%python3"})

WORKSHOP_EXPECTED_BADGES: dict[str, int] = {
    "bigquery-ai-ml-bigframes": 5,
    "bigquery-graph": 5,
    "agent-platform-mlops": 4,
    "model-armor": 4,
    "apache-spark-ml": 4,
    "ai-native-harness-engineering": 4,
    "machine-learning": 2,
}

SKIP_DIR_NAMES = frozenset({
    ".git",
    ".venv",
    "__pycache__",
    ".ipynb_checkpoints",
    ".cache",
    ".pytest_cache",
    ".ruff_cache",
    "node_modules",
    ".authoring",
    ".agents",
})


def strip_ipython_magics(code: str) -> str | None:
    """Return Python source with IPython magics stripped, or None if cell is a non-Python cell magic."""
    lines = code.splitlines()
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("%%"):
            magic_head = stripped.split()[0]
            if magic_head in PYTHON_CELL_MAGICS:
                lines[idx] = "# " + line
                break
            return None
        break

    candidate = "\n".join(lines)
    try:
        ast.parse(candidate)
        return candidate
    except SyntaxError:
        pass

    cleaned_lines: list[str] = []
    in_magic_cont = False
    for line in lines:
        if in_magic_cont:
            cleaned_lines.append("# " + line)
            in_magic_cont = line.rstrip().endswith("\\")
            continue
        m_assign = ASSIGN_BANG_RE.match(line)
        if m_assign:
            cleaned_lines.append(f"{m_assign.group(1)}[]")
            in_magic_cont = line.rstrip().endswith("\\")
            continue
        s = line.lstrip()
        if (s.startswith("!") and not s.startswith("!=")) or LINE_MAGIC_RE.match(s):
            cleaned_lines.append("# " + line)
            in_magic_cont = line.rstrip().endswith("\\")
        else:
            cleaned_lines.append(line)
    return "\n".join(cleaned_lines)


def _infer_rel_repo_path(nb_path: Path) -> str:
    resolved = nb_path.resolve()
    root_resolved = REPO_ROOT.resolve()
    if resolved.is_relative_to(root_resolved):
        return resolved.relative_to(root_resolved).as_posix()
    parts = resolved.parts
    for idx in range(len(parts) - 2, -1 - 1, -1):
        if idx >= 0 and parts[idx] in {"workshops", "learning", "demos"}:
            return "/".join(parts[idx:])
    return nb_path.name


def _is_namespace_call(node: ast.AST, *, allow_local_ns: bool) -> bool:
    if not isinstance(node, ast.Call) or node.args or node.keywords:
        return False
    if not isinstance(node.func, ast.Name):
        return False
    allowed = {"globals", "locals", "vars", "dir"} if allow_local_ns else {"globals"}
    return node.func.id in allowed


def _classify_file_guard(expr: ast.expr, *, allow_local_ns: bool) -> tuple[bool, bool]:
    """Return `(guarantees_when_true, guarantees_when_false)` that `__file__` is defined."""
    if (
        isinstance(expr, ast.Compare)
        and len(expr.ops) == 1
        and len(expr.comparators) == 1
        and isinstance(expr.left, ast.Constant)
        and expr.left.value == "__file__"
        and _is_namespace_call(expr.comparators[0], allow_local_ns=allow_local_ns)
    ):
        if isinstance(expr.ops[0], ast.In):
            return True, False
        if isinstance(expr.ops[0], ast.NotIn):
            return False, True
    if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.Not):
        t, f = _classify_file_guard(expr.operand, allow_local_ns=allow_local_ns)
        return f, t
    if isinstance(expr, ast.BoolOp):
        sub = [_classify_file_guard(v, allow_local_ns=allow_local_ns) for v in expr.values]
        if isinstance(expr.op, ast.And):
            return any(t for t, _ in sub), all(f for _, f in sub)
        if isinstance(expr.op, ast.Or):
            return all(t for t, _ in sub), any(f for _, f in sub)
    return False, False


def _block_terminates(stmts: Sequence[ast.stmt]) -> bool:
    return bool(stmts) and isinstance(stmts[-1], (ast.Return, ast.Raise, ast.Continue, ast.Break))


def find_unguarded_dunder_file(tree: ast.AST) -> list[int]:
    """Return sorted 1-based line numbers of any unguarded `__file__` load in `tree`."""
    bad_lines: list[int] = []

    def visit_node(node: ast.AST, *, guarded: bool, allow_local_ns: bool) -> None:
        if isinstance(node, ast.Name) and node.id == "__file__" and isinstance(node.ctx, ast.Load):
            if not guarded:
                bad_lines.append(node.lineno)
            return

        if isinstance(node, ast.IfExp):
            visit_node(node.test, guarded=guarded, allow_local_ns=allow_local_ns)
            t, f = _classify_file_guard(node.test, allow_local_ns=allow_local_ns)
            visit_node(node.body, guarded=guarded or t, allow_local_ns=allow_local_ns)
            visit_node(node.orelse, guarded=guarded or f, allow_local_ns=allow_local_ns)
            return

        if isinstance(node, ast.BoolOp):
            cur_guarded = guarded
            is_and = isinstance(node.op, ast.And)
            for val in node.values:
                visit_node(val, guarded=cur_guarded, allow_local_ns=allow_local_ns)
                t, f = _classify_file_guard(val, allow_local_ns=allow_local_ns)
                if (is_and and t) or (not is_and and f):
                    cur_guarded = True
            return

        if isinstance(node, ast.If):
            visit_node(node.test, guarded=guarded, allow_local_ns=allow_local_ns)
            t, f = _classify_file_guard(node.test, allow_local_ns=allow_local_ns)
            visit_stmts(node.body, guarded=guarded or t, allow_local_ns=allow_local_ns)
            visit_stmts(node.orelse, guarded=guarded or f, allow_local_ns=allow_local_ns)
            return

        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            for dec in node.decorator_list:
                visit_node(dec, guarded=guarded, allow_local_ns=allow_local_ns)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for default in (*node.args.defaults, *(d for d in node.args.kw_defaults if d is not None)):
                    visit_node(default, guarded=guarded, allow_local_ns=allow_local_ns)
                for arg in (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs):
                    if arg.annotation:
                        visit_node(arg.annotation, guarded=guarded, allow_local_ns=allow_local_ns)
                if node.args.vararg and node.args.vararg.annotation:
                    visit_node(node.args.vararg.annotation, guarded=guarded, allow_local_ns=allow_local_ns)
                if node.args.kwarg and node.args.kwarg.annotation:
                    visit_node(node.args.kwarg.annotation, guarded=guarded, allow_local_ns=allow_local_ns)
                if node.returns:
                    visit_node(node.returns, guarded=guarded, allow_local_ns=allow_local_ns)
            else:
                for base in node.bases:
                    visit_node(base, guarded=guarded, allow_local_ns=allow_local_ns)
                for kw in node.keywords:
                    visit_node(kw.value, guarded=guarded, allow_local_ns=allow_local_ns)
            visit_stmts(node.body, guarded=guarded, allow_local_ns=False)
            return

        if isinstance(node, (ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            for child in ast.iter_child_nodes(node):
                visit_node(child, guarded=guarded, allow_local_ns=False)
            return

        if isinstance(node, ast.Module):
            visit_stmts(node.body, guarded=guarded, allow_local_ns=allow_local_ns)
            return

        for child in ast.iter_child_nodes(node):
            visit_node(child, guarded=guarded, allow_local_ns=allow_local_ns)

    def visit_stmts(stmts: Sequence[ast.stmt], *, guarded: bool, allow_local_ns: bool) -> None:
        cur_guarded = guarded
        for stmt in stmts:
            visit_node(stmt, guarded=cur_guarded, allow_local_ns=allow_local_ns)
            if isinstance(stmt, ast.If) and not stmt.orelse and _block_terminates(stmt.body):
                _, f = _classify_file_guard(stmt.test, allow_local_ns=allow_local_ns)
                if f:
                    cur_guarded = True

    visit_node(tree, guarded=False, allow_local_ns=True)
    return sorted(set(bad_lines))


def _check_header_cells(nb_path: Path, cells: list[dict], rel_repo_path: str) -> list[str]:
    errors: list[str] = []
    if not cells:
        return errors

    # Cell 0: Collapsed Apache-2.0 Copyright & License
    c0 = cells[0]
    c0_meta = c0.get("metadata", {}) if isinstance(c0.get("metadata"), dict) else {}
    c0_tags = c0_meta.get("tags", [])
    if c0.get("cell_type") != "code":
        errors.append(f"{nb_path}: Cell 0 must be a 'code' cell, got {c0.get('cell_type')!r}")
    if not isinstance(c0_tags, list) or "license" not in c0_tags:
        errors.append(f"{nb_path}: Cell 0 metadata.tags must include 'license'")
    if c0_meta.get("cellView") != "form":
        errors.append(f"{nb_path}: Cell 0 metadata.cellView must equal 'form'")
    if c0.get("outputs"):
        errors.append(f"{nb_path}: Cell 0 license cell must have empty outputs")
    if c0.get("execution_count") is not None:
        errors.append(f"{nb_path}: Cell 0 license cell must have execution_count=None")

    src0 = "".join(c0.get("source", []))
    src0_lines = src0.splitlines()
    if not src0_lines or src0_lines[0].strip() != "# @title Copyright & License (click to expand)":
        errors.append(f"{nb_path}: Cell 0 must start with '# @title Copyright & License (click to expand)'")
    if any(ln.strip() and not ln.lstrip().startswith("#") for ln in src0_lines):
        errors.append(f"{nb_path}: Cell 0 license cell must contain only '#' comment/blank lines")
    if AUTHOR_NAME not in src0 or AUTHOR_LINKEDIN not in src0:
        errors.append(f"{nb_path}: Cell 0 must include '{AUTHOR_NAME}' and LinkedIn URL '{AUTHOR_LINKEDIN}'")
    if "Apache License, Version 2.0" not in src0:
        errors.append(f"{nb_path}: Cell 0 must reference 'Apache License, Version 2.0'")

    if len(cells) < 2:
        return errors

    # Cell 1: Markdown H1 + non-floating HTML launch badge table + single Author LinkedIn line
    c1 = cells[1]
    if c1.get("cell_type") != "markdown":
        errors.append(f"{nb_path}: Cell 1 must be a 'markdown' cell, got {c1.get('cell_type')!r}")
    else:
        src1 = "".join(c1.get("source", []))
        non_empty_c1 = [ln for ln in src1.splitlines() if ln.strip()]
        if not non_empty_c1 or not any(ln.startswith("# ") and ln[2:].strip() for ln in non_empty_c1):
            errors.append(f"{nb_path}: Cell 1 must contain an H1 '# ' heading")
        if FLOATING_TABLE_RE.search(src1):
            errors.append(f"{nb_path}: Cell 1 badge <table> must not use floating align= attribute")
        table_match = FIRST_TABLE_RE.search(src1)
        if not table_match:
            errors.append(f"{nb_path}: Cell 1 missing HTML <table> launch badge bar")
        else:
            table_html = table_match.group(0)
            hrefs = TABLE_HREF_RE.findall(table_html)
            raw_url = f"https://raw.githubusercontent.com/{DEFAULT_REPO_SLUG}/{DEFAULT_BRANCH}/{rel_repo_path}"
            enc_raw = urllib.parse.quote(raw_url, safe=":")
            expected_gh = f"https://github.com/{DEFAULT_REPO_SLUG}/blob/{DEFAULT_BRANCH}/{rel_repo_path}"
            expected_colab = (
                f"https://colab.research.google.com/github/{DEFAULT_REPO_SLUG}/blob/{DEFAULT_BRANCH}/{rel_repo_path}"
            )
            expected_ce = f"https://console.cloud.google.com/vertex-ai/colab/import/{enc_raw}"
            expected_wb = f"https://console.cloud.google.com/vertex-ai/workbench/deploy-notebook?download_url={raw_url}"
            expected_bq = f"https://console.cloud.google.com/bigquery/import?url={raw_url}"
            if expected_gh not in hrefs:
                errors.append(
                    f"{nb_path}: Cell 1 missing exact View on GitHub badge URL '{expected_gh}'"
                )
            if expected_colab not in hrefs:
                errors.append(
                    f"{nb_path}: Cell 1 missing exact Open in Colab badge URL '{expected_colab}'"
                )

            rel_parts = rel_repo_path.split("/")
            if len(rel_parts) >= 3 and rel_parts[0] == "workshops":
                ws_name = rel_parts[1]
                expected_count = WORKSHOP_EXPECTED_BADGES.get(ws_name)
                if expected_count is not None and len(hrefs) != expected_count:
                    errors.append(
                        f"{nb_path}: Expected {expected_count} launch badges for workshop '{ws_name}', got {len(hrefs)}"
                    )
                if expected_count == 5 and expected_bq not in hrefs:
                    errors.append(
                        f"{nb_path}: Missing exact Open in BigQuery Studio badge URL '{expected_bq}' for '{ws_name}'"
                    )
                if expected_count in {4, 5}:
                    if expected_ce not in hrefs:
                        errors.append(
                            f"{nb_path}: Missing exact Open in Colab Enterprise badge URL '{expected_ce}' for '{ws_name}'"
                        )
                    if expected_wb not in hrefs:
                        errors.append(
                            f"{nb_path}: Missing exact Open in Vertex AI Workbench badge URL '{expected_wb}' for '{ws_name}'"
                        )
            elif rel_parts[0] == "learning" and "templates" not in rel_parts and "scale_on_gcp" in nb_path.name:
                if len(hrefs) not in {4, 5}:
                    errors.append(
                        f"{nb_path}: Expected 4 or 5 launch badges for learning cloud notebook, got {len(hrefs)}"
                    )
                if expected_ce not in hrefs:
                    errors.append(
                        f"{nb_path}: Missing exact Open in Colab Enterprise badge URL '{expected_ce}'"
                    )
                if expected_wb not in hrefs:
                    errors.append(
                        f"{nb_path}: Missing exact Open in Vertex AI Workbench badge URL '{expected_wb}'"
                    )
                if (
                    len(hrefs) == 5 or any("console.cloud.google.com/bigquery/import" in h for h in hrefs)
                ) and expected_bq not in hrefs:
                    errors.append(
                        f"{nb_path}: Missing exact Open in BigQuery Studio badge URL '{expected_bq}'"
                    )

        author_exact_count = src1.count(AUTHOR_MARKDOWN)
        author_label_count = src1.count("**Author:**")
        if author_exact_count != 1 or author_label_count != 1:
            errors.append(
                f"{nb_path}: Cell 1 must contain exactly 1 '{AUTHOR_MARKDOWN}' line "
                f"(found exact={author_exact_count}, '**Author:**'={author_label_count})"
            )

    if len(cells) < 3:
        return errors

    # Cell 2: Setup code cell
    c2 = cells[2]
    c2_meta = c2.get("metadata", {}) if isinstance(c2.get("metadata"), dict) else {}
    c2_tags = c2_meta.get("tags", [])
    if c2.get("cell_type") != "code":
        errors.append(f"{nb_path}: Cell 2 must be a 'code' setup cell, got {c2.get('cell_type')!r}")
    if not isinstance(c2_tags, list) or "setup" not in c2_tags:
        errors.append(f"{nb_path}: Cell 2 metadata.tags must include 'setup'")

    return errors


def check_notebook_file(nb_path: Path, require_clean_outputs: bool = True) -> list[str]:
    if not nb_path.exists():
        return [f"{nb_path}: File does not exist"]
    errors: list[str] = []
    try:
        raw_text = nb_path.read_text(encoding="utf-8")
        nb = json.loads(raw_text)
    except Exception as exc:
        return [f"{nb_path}: Invalid JSON: {exc}"]

    nb_major = nb.get("nbformat")
    nb_minor = nb.get("nbformat_minor", 0)
    if nb_major != 4:
        errors.append(f"{nb_path}: Expected nbformat 4, got {nb_major}")
    if not isinstance(nb_minor, int) or nb_minor < 4:
        errors.append(f"{nb_path}: Expected nbformat_minor >= 4, got {nb_minor}")

    cells = nb.get("cells", [])
    if not isinstance(cells, list):
        return [f"{nb_path}: 'cells' must be a list"]
    if len(cells) < 4:
        errors.append(f"{nb_path}: Expected >= 4 cells, got {len(cells)}")

    if isinstance(nb_minor, int) and nb_minor >= 5:
        seen_ids: set[str] = set()
        for idx, cell in enumerate(cells):
            cid = cell.get("id")
            if not isinstance(cid, str) or not CELL_ID_RE.match(cid):
                errors.append(f"{nb_path}: Missing or invalid cell id in cell {idx}: {cid!r}")
            elif cid in seen_ids:
                errors.append(f"{nb_path}: Duplicate cell id {cid!r} in cell {idx}")
            else:
                seen_ids.add(cid)

    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            nb_node = nbformat.reads(raw_text, as_version=4)
            nbformat.validate(nb_node)
        for w in caught:
            if "MissingIDFieldWarning" in w.category.__name__:
                errors.append(f"{nb_path}: nbformat MissingIDFieldWarning: {w.message}")
    except Exception as exc:
        errors.append(f"{nb_path}: nbformat schema validation failed: {exc}")

    rel_repo_path = _infer_rel_repo_path(nb_path)
    errors.extend(_check_header_cells(nb_path, cells, rel_repo_path))

    full_source = "\n".join("".join(c.get("source", [])) for c in cells)
    norm_path = str(nb_path).replace("\\", "/")
    if ("workshops/" in norm_path or rel_repo_path.startswith("workshops/")) and "notebooklm" in full_source.lower():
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
                    tree = ast.parse(py_src, filename=f"{nb_path}#cell-{idx}")
                    compile(
                        py_src,
                        f"{nb_path}#cell-{idx}",
                        "exec",
                        flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT,
                    )
                except SyntaxError as exc:
                    errors.append(f"{nb_path}: SyntaxError in code cell {idx}: {exc}")
                    continue
                bad_file_lines = find_unguarded_dunder_file(tree)
                for lineno in bad_file_lines:
                    errors.append(
                        f"{nb_path}: Unguarded '__file__' reference in code cell {idx} line {lineno} "
                        "(guard with `'__file__' in globals()`)"
                    )

    return errors


def _expand_notebook_targets(raw_items: Sequence[str]) -> list[Path]:
    targets: list[Path] = []
    for raw in raw_items:
        p = Path(raw)
        if p.is_dir():
            for child in sorted(p.rglob("*.ipynb")):
                if any(part in SKIP_DIR_NAMES for part in child.parts):
                    continue
                targets.append(child)
        else:
            targets.append(p)
    return targets


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate Jupyter Notebooks across workshops.")
    parser.add_argument(
        "files",
        nargs="*",
        help="Explicit .ipynb files or directories to check (defaults to git ls-files 'workshops/**/*.ipynb')",
    )
    parser.add_argument("--workshop", type=str, default=None, help="Scope check to a single workshop name or path")
    parser.add_argument("--allow-outputs", action="store_true", help="Do not fail on non-empty cell outputs")
    args = parser.parse_args(argv)

    if args.files:
        targets = _expand_notebook_targets(args.files)
    else:
        wpath = (
            (args.workshop if args.workshop.startswith("workshops/") else f"workshops/{args.workshop}")
            if args.workshop
            else "workshops"
        )
        out = subprocess.check_output(  # noqa: S603
            [GIT_BIN, "ls-files", "--cached", "--others", "--exclude-standard", wpath],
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
