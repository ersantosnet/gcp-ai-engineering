# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Verify ADK lesson README code, YAML, and shell snippets match real lesson files.

Usage:
  python3 tools/check_adk_snippets.py <workshop_or_lesson_path> [...]
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
import textwrap
from collections.abc import Iterator, Sequence
from pathlib import Path

try:
    import yaml  # type: ignore[import-untyped]
except ImportError:  # pragma: no cover
    yaml = None

REPO_ROOT = Path(__file__).resolve().parent.parent

ADK_CURRICULUM_MODULE_RE = re.compile(r"^m(?!00_)\d{2}_[a-z0-9_]+$")
ADK_LESSON_DIR_RE = re.compile(r"^l\d{2}_\d+_[a-z0-9_]+$")
FENCE_OPEN_RE = re.compile(r"^[ \t]*(`{3,}|~{3,})(.*)$")
H2_HEADING_RE = re.compile(r"^##\s+(.*)$")
YAML_TOP_KEY_RE = re.compile(r"^([A-Za-z0-9_.-]+)\s*:")
PYTHON_CMD_RE = re.compile(
    r"(?:^|[;&|]\s*)"
    r"(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*"
    r"(?:uv\s+run\s+(?:--[^\s]+(?:\s+[^\s-]+)?\s+)*)?"
    r"python3?\s+(?:-[A-Za-z0-9]+(?:\s+[^\s-]+)?\s+)*"
    r"([A-Za-z0-9_./-]+\.py)\b"
)
UV_DIRECTORY_FLAG_RE = re.compile(r"--directory(?:=|\s+)([^\s]+)")
CD_CMD_RE = re.compile(r"^\s*cd\s+([^\s;&|]+)")
UVICORN_A2A_BAD_RE = re.compile(r"\buvicorn\b[^\n]*agent:a2a_app\b")
HOST_ZERO_RE = re.compile(r"--host(?:=|\s+)0\.0\.0\.0\b")
EXCLUDED_DIRS: frozenset[str] = frozenset(
    {".venv", "venv", "__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache", ".adk", ".terraform"}
)


def _iter_readme_fences(md_text: str) -> Iterator[tuple[str, str, int, str]]:
    """Yield `(active_h2_heading, lang, block_start_lineno, block_code)` for each fenced block."""
    active_h2 = ""
    in_fence = False
    fence_char = ""
    fence_len = 0
    fence_lang = ""
    fence_start_line = 0
    buf: list[str] = []

    for lineno, raw_line in enumerate(md_text.splitlines(), 1):
        if not in_fence:
            h2_m = H2_HEADING_RE.match(raw_line)
            if h2_m:
                active_h2 = h2_m.group(1).strip()
                continue
            open_m = FENCE_OPEN_RE.match(raw_line)
            if open_m and ("`" not in open_m.group(2) if open_m.group(1)[0] == "`" else True):
                in_fence = True
                fence_char = open_m.group(1)[0]
                fence_len = len(open_m.group(1))
                fence_lang = open_m.group(2).strip()
                fence_start_line = lineno + 1
                buf = []
        else:
            if re.match(rf"^[ \t]*{re.escape(fence_char)}{{{fence_len},}}[ \t]*$", raw_line):
                yield active_h2, fence_lang, fence_start_line, "\n".join(buf)
                in_fence = False
            else:
                buf.append(raw_line)


def _collect_assign_names(target: ast.AST, out: set[str]) -> None:
    if isinstance(target, ast.Name):
        out.add(target.id)
    elif isinstance(target, (ast.Tuple, ast.List)):
        for elt in target.elts:
            _collect_assign_names(elt, out)


def _collect_yaml_keys(obj: object, all_keys: set[str], top_keys: set[str], *, is_top: bool = False) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(k, str):
                all_keys.add(k)
                if is_top:
                    top_keys.add(k)
            _collect_yaml_keys(v, all_keys, top_keys, is_top=False)
    elif isinstance(obj, list):
        for item in obj:
            _collect_yaml_keys(item, all_keys, top_keys, is_top=False)


def _build_lesson_index(
    lesson_dir: Path,
    workshop_dir: Path | None,
) -> tuple[set[str], set[str], set[str], bool]:
    """Return `(defined_symbols, yaml_all_keys, yaml_top_keys, has_yaml_files)`."""
    defined_symbols: set[str] = set()
    yaml_all_keys: set[str] = set()
    yaml_top_keys: set[str] = set()
    has_yaml_files = False

    py_sources: list[Path] = sorted(lesson_dir.glob("*.py"))
    yaml_sources: list[Path] = sorted(list(lesson_dir.glob("*.yaml")) + list(lesson_dir.glob("*.yml")))

    if workshop_dir is not None:
        ref_app = workshop_dir / "reference_app"
        if ref_app.is_dir():
            for p in sorted(ref_app.rglob("*.py")):
                if not any(part in EXCLUDED_DIRS for part in p.parts):
                    py_sources.append(p)
            for ext in ("*.yaml", "*.yml"):
                for p in sorted(ref_app.rglob(ext)):
                    if not any(part in EXCLUDED_DIRS for part in p.parts):
                        yaml_sources.append(p)

    for py_path in py_sources:
        try:
            tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
        except (OSError, UnicodeDecodeError, SyntaxError):
            continue
        for node in tree.body:
            if isinstance(node, ast.Assign):
                for tgt in node.targets:
                    _collect_assign_names(tgt, defined_symbols)
            elif isinstance(node, ast.AnnAssign):
                _collect_assign_names(node.target, defined_symbols)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                defined_symbols.add(node.name)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    defined_symbols.add(alias.name)
                    defined_symbols.add(alias.name.split(".", 1)[0])
                    if alias.asname:
                        defined_symbols.add(alias.asname)
            elif isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    defined_symbols.add(alias.name)
                    if alias.asname:
                        defined_symbols.add(alias.asname)

    for yml_path in yaml_sources:
        has_yaml_files = True
        try:
            raw = yml_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for line in raw.splitlines():
            m = YAML_TOP_KEY_RE.match(line)
            if m:
                yaml_top_keys.add(m.group(1))
                yaml_all_keys.add(m.group(1))
        if yaml is not None:
            try:
                for doc in yaml.safe_load_all(raw):
                    _collect_yaml_keys(doc, yaml_all_keys, yaml_top_keys, is_top=True)
            except yaml.YAMLError:
                continue

    return defined_symbols, yaml_all_keys, yaml_top_keys, has_yaml_files


def _is_illustrative_snippet(block_code: str) -> bool:
    for line in block_code.splitlines():
        stripped = line.strip().lower()
        if not stripped:
            continue
        return stripped.startswith("#") and ("illustrative" in stripped or "pseudo" in stripped)
    return False


def _has_forbidden_tool_module_key_in_obj(obj: object) -> bool:
    if isinstance(obj, dict):
        tools_val = obj.get("tools")
        if isinstance(tools_val, list):
            for item in tools_val:
                if isinstance(item, dict) and "module" in item:
                    return True
        for val in obj.values():
            if _has_forbidden_tool_module_key_in_obj(val):
                return True
    elif isinstance(obj, list):
        return any(_has_forbidden_tool_module_key_in_obj(item) for item in obj)
    return False


def _find_forbidden_tool_module_line(block_code: str) -> int | None:
    """Return 0-based line offset if `module:` appears under a `tools:` YAML block."""
    in_tools = False
    tools_indent = -1
    for idx, line in enumerate(block_code.splitlines()):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        if re.match(r"^(?:-\s*)?tools\s*:", stripped):
            in_tools = True
            tools_indent = indent
            continue
        if in_tools:
            if indent <= tools_indent and not stripped.startswith("-"):
                in_tools = False
            elif re.match(r"^(?:-\s*)?module\s*:", stripped):
                return idx
    return None


def _check_python_ast_common(tree: ast.Module, readme_path: Path, start_line: int) -> list[str]:
    """Check uncalled `is_final_response`, `has_api_key = True`, and `sys.path.insert`."""
    errors: list[str] = []
    parent_map: dict[ast.AST, ast.AST] = {}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            parent_map[child] = parent

    sys_aliases: set[str] = {"sys"}
    sys_path_aliases: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "sys":
                    sys_aliases.add(alias.asname or alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module == "sys":
            for alias in node.names:
                if alias.name == "path":
                    sys_path_aliases.add(alias.asname or alias.name)

    for node in ast.walk(tree):
        lineno = start_line + getattr(node, "lineno", 1) - 1
        if isinstance(node, ast.Attribute) and node.attr == "is_final_response":
            parent = parent_map.get(node)
            is_called = isinstance(parent, ast.Call) and parent.func is node
            is_callable_arg = (
                isinstance(parent, ast.Call)
                and isinstance(parent.func, ast.Name)
                and parent.func.id == "callable"
                and node in parent.args
            )
            if not is_called and not is_callable_arg:
                errors.append(
                    f"{readme_path}:{lineno}: Uncalled 'is_final_response' attribute in README snippet; "
                    "use event.is_final_response()"
                )
        elif isinstance(node, ast.Assign):
            if isinstance(node.value, ast.Constant) and node.value.value is True:
                for tgt in node.targets:
                    if isinstance(tgt, ast.Name) and tgt.id.lower() == "has_api_key":
                        errors.append(
                            f"{readme_path}:{lineno}: Prohibited 'has_api_key = True' pattern in README snippet"
                        )
        elif isinstance(node, ast.AnnAssign):
            if (
                isinstance(node.target, ast.Name)
                and node.target.id.lower() == "has_api_key"
                and isinstance(node.value, ast.Constant)
                and node.value.value is True
            ):
                errors.append(
                    f"{readme_path}:{lineno}: Prohibited 'has_api_key = True' pattern in README snippet"
                )
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr == "insert":
                target_val = node.func.value
                is_sys_path = (
                    isinstance(target_val, ast.Attribute)
                    and target_val.attr == "path"
                    and isinstance(target_val.value, ast.Name)
                    and target_val.value.id in sys_aliases
                ) or (isinstance(target_val, ast.Name) and target_val.id in sys_path_aliases)
                if is_sys_path:
                    errors.append(
                        f"{readme_path}:{lineno}: Prohibited 'sys.path.insert' in README snippet"
                    )
    return errors


def _script_target_exists(
    script_rel: str,
    *,
    lesson_dir: Path,
    workshop_dir: Path | None,
    current_cd: Path | None,
    uv_dir_arg: str | None,
) -> bool:
    candidates: list[Path] = []
    if uv_dir_arg:
        uv_dir_path = Path(uv_dir_arg)
        if not uv_dir_path.is_absolute():
            if workshop_dir is not None:
                candidates.append(workshop_dir / uv_dir_path / script_rel)
            candidates.append(REPO_ROOT / uv_dir_path / script_rel)
            candidates.append(lesson_dir / uv_dir_path / script_rel)
        else:
            candidates.append(uv_dir_path / script_rel)
    if current_cd is not None:
        candidates.append(current_cd / script_rel)
    candidates.append(lesson_dir / script_rel)
    if "/" in script_rel:
        if workshop_dir is not None:
            candidates.append(workshop_dir / script_rel)
        candidates.append(REPO_ROOT / script_rel)
    return any(c.is_file() for c in candidates)


def check_lesson_dir(lesson_dir: Path, *, workshop_dir: Path | None = None) -> list[str]:
    """Validate code, YAML, and shell fenced snippets in `lesson_dir / 'README.md'`."""
    readme_path = lesson_dir / "README.md"
    if not readme_path.is_file():
        return [f"{readme_path}:1: Missing lesson README.md"]

    inferred_ws = workshop_dir
    if (
        inferred_ws is None
        and len(lesson_dir.parents) >= 2
        and ADK_CURRICULUM_MODULE_RE.match(lesson_dir.parent.name)
    ):
        inferred_ws = lesson_dir.parent.parent

    defined_symbols, yaml_all_keys, yaml_top_keys, has_yaml_files = _build_lesson_index(
        lesson_dir, inferred_ws
    )
    readme_text = readme_path.read_text(encoding="utf-8")
    errors: list[str] = []

    for heading, raw_lang, start_line, block_code in _iter_readme_fences(readme_text):
        lang = raw_lang.split()[0].lower() if raw_lang.strip() else ""
        in_walkthrough = "code walkthrough" in heading.lower()

        if lang in {"python", "py"}:
            dedented = textwrap.dedent(block_code)
            try:
                tree = ast.parse(dedented, filename=str(readme_path))
            except SyntaxError:
                continue

            errors.extend(_check_python_ast_common(tree, readme_path, start_line))

            if in_walkthrough and not _is_illustrative_snippet(block_code):
                for node in tree.body:
                    lineno = start_line + getattr(node, "lineno", 1) - 1
                    if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                        if node.name not in defined_symbols:
                            errors.append(
                                f"{readme_path}:{lineno}: Code Walkthrough defines '{node.name}' "
                                "which does not exist in lesson .py files"
                            )
                    elif isinstance(node, ast.ImportFrom):
                        mod = node.module or ""
                        if mod in {"google.adk", "adk_lab"} or mod.startswith(("google.adk.", "adk_lab.")):
                            for alias in node.names:
                                if alias.name == "*":
                                    continue
                                if alias.name not in defined_symbols and (
                                    not alias.asname or alias.asname not in defined_symbols
                                ):
                                    errors.append(
                                        f"{readme_path}:{lineno}: Code Walkthrough imports '{alias.name}' "
                                        f"from '{mod}' which is not imported in lesson .py files"
                                    )
                    elif isinstance(node, ast.Assign):
                        for tgt in node.targets:
                            if (
                                isinstance(tgt, ast.Name)
                                and tgt.id in {"root_agent", "app"}
                                and tgt.id not in defined_symbols
                            ):
                                errors.append(
                                    f"{readme_path}:{lineno}: Code Walkthrough assigns '{tgt.id}' "
                                    "which is not exported in lesson .py files"
                                )
                    elif (
                        isinstance(node, ast.AnnAssign)
                        and isinstance(node.target, ast.Name)
                        and node.target.id in {"root_agent", "app"}
                        and node.target.id not in defined_symbols
                    ):
                        errors.append(
                            f"{readme_path}:{lineno}: Code Walkthrough assigns '{node.target.id}' "
                            "which is not exported in lesson .py files"
                        )

        elif lang in {"yaml", "yml"} and not _is_illustrative_snippet(block_code):
            bad_mod_offset = _find_forbidden_tool_module_line(block_code)
            if bad_mod_offset is not None:
                errors.append(
                    f"{readme_path}:{start_line + bad_mod_offset}: Forbidden YAML 'module:' key under 'tools:' "
                    "(ADK ToolConfig uses extra='forbid')"
                )
            elif yaml is not None:
                try:
                    yaml_docs = list(yaml.safe_load_all(block_code))
                except yaml.YAMLError:
                    yaml_docs = []
                for doc in yaml_docs:
                    if _has_forbidden_tool_module_key_in_obj(doc):
                        errors.append(
                            f"{readme_path}:{start_line}: Forbidden YAML 'module:' key under 'tools:' "
                            "(ADK ToolConfig uses extra='forbid')"
                        )
                        break

            if in_walkthrough and has_yaml_files:
                valid_keys = yaml_top_keys | yaml_all_keys
                for offset, raw_line in enumerate(block_code.splitlines()):
                    m_key = YAML_TOP_KEY_RE.match(raw_line)
                    if m_key and m_key.group(1) not in valid_keys:
                        errors.append(
                            f"{readme_path}:{start_line + offset}: YAML snippet top-level key "
                            f"'{m_key.group(1)}' does not exist in lesson YAML file(s)"
                        )

        elif lang in {"bash", "sh", "shell", "zsh"}:
            current_cd: Path | None = None
            for offset, raw_line in enumerate(block_code.splitlines()):
                line_no = start_line + offset
                stripped = raw_line.strip()
                if not stripped or stripped.startswith("#"):
                    continue
                if UVICORN_A2A_BAD_RE.search(stripped):
                    errors.append(
                        f"{readme_path}:{line_no}: Prohibited 'uvicorn ... agent:a2a_app' command in README snippet"
                    )
                if HOST_ZERO_RE.search(stripped):
                    errors.append(
                        f"{readme_path}:{line_no}: Prohibited '--host 0.0.0.0' in README shell snippet; bind 127.0.0.1"
                    )
                cd_m = CD_CMD_RE.match(stripped)
                if cd_m:
                    cd_target = cd_m.group(1).strip("\"'")
                    if not cd_target.startswith(("/", "$", "~")):
                        for base in [d for d in (current_cd, lesson_dir, inferred_ws, REPO_ROOT) if d is not None]:
                            cand = (base / cd_target).resolve()
                            if cand.is_dir():
                                current_cd = cand
                                break
                uv_dir_m = UV_DIRECTORY_FLAG_RE.search(stripped)
                uv_dir_arg = uv_dir_m.group(1).strip("\"'") if uv_dir_m else None
                for cmd_m in PYTHON_CMD_RE.finditer(stripped):
                    script_rel = cmd_m.group(1)
                    if script_rel.startswith(("/", "$", "~", "-")):
                        continue
                    if not _script_target_exists(
                        script_rel,
                        lesson_dir=lesson_dir,
                        workshop_dir=inferred_ws,
                        current_cd=current_cd,
                        uv_dir_arg=uv_dir_arg,
                    ):
                        errors.append(
                            f"{readme_path}:{line_no}: Shell snippet references missing script '{script_rel}'"
                        )

    return errors


def check_workshop_snippets(workshop_dir: Path) -> list[str]:
    """Validate snippets across all curriculum lesson directories in `workshop_dir`."""
    errors: list[str] = []
    if not workshop_dir.is_dir():
        return [f"{workshop_dir}:1: Directory does not exist"]
    for mod_dir in sorted(workshop_dir.iterdir(), key=lambda p: p.name):
        if not mod_dir.is_dir() or not ADK_CURRICULUM_MODULE_RE.match(mod_dir.name):
            continue
        for lesson_dir in sorted(mod_dir.iterdir(), key=lambda p: p.name):
            if lesson_dir.is_dir() and ADK_LESSON_DIR_RE.match(lesson_dir.name):
                errors.extend(check_lesson_dir(lesson_dir, workshop_dir=workshop_dir))
    return errors


def _is_workshop_dir(path: Path) -> bool:
    return any(
        d.is_dir() and ADK_CURRICULUM_MODULE_RE.match(d.name)
        for d in path.iterdir()
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify ADK lesson README code, YAML, and shell snippets against real lesson files."
    )
    parser.add_argument(
        "paths",
        nargs="+",
        help="One or more ADK workshop directories or individual lesson directories.",
    )
    args = parser.parse_args(argv)

    all_errors: list[str] = []
    for raw in args.paths:
        target = Path(raw)
        if not target.is_dir():
            all_errors.append(f"{target}:1: Directory does not exist")
            continue
        if _is_workshop_dir(target):
            all_errors.extend(check_workshop_snippets(target))
        else:
            all_errors.extend(check_lesson_dir(target))

    if all_errors:
        for err in all_errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        return 1

    print("[OK] All ADK README snippets match real lesson files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
