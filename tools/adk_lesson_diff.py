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
"""Generate or verify lesson-to-lesson `agent.py` diffs in ADK lesson READMEs.

Usage:
  python3 tools/adk_lesson_diff.py --workshop <slug|all> [--check | --write] [--lesson <rel_path>]
"""

from __future__ import annotations

import argparse
import difflib
import re
import sys
from collections.abc import Sequence
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
ADK_WORKSHOPS: tuple[str, ...] = (
    "google-adk-basics",
    "google-adk-intermediate",
    "google-adk-advanced",
    "google-adk-agentcli",
)

ADK_CURRICULUM_MODULE_RE = re.compile(r"^m(?!00_)(\d{2})_[a-z0-9_]+$")
ADK_LESSON_DIR_RE = re.compile(r"^l(\d{2})_(\d+)_[a-z0-9_]+$")

DIFF_START_MARKER = "<!-- adk-lesson-diff:start -->"
DIFF_END_MARKER = "<!-- adk-lesson-diff:end -->"
DIFF_BASE_RE = re.compile(r"<!--\s*adk-diff-base:\s*([^\s>]+)\s*-->", re.IGNORECASE)
WHAT_CHANGED_HEADING_RE = re.compile(r"^##\s[^\n]*\bWhat\s+Changed\b[^\n]*$", re.IGNORECASE)
NEXT_H2_RE = re.compile(r"^##\s+")
DIFF_FENCE_RE = re.compile(
    r"```diff[ \t]*\r?\n((?:(?!```diff[ \t]*\r?\n|\r?\n```)[\s\S])*)\r?\n```"
)
NO_CHANGES_PLACEHOLDER = "# No changes to agent.py"


def _strip_leading_license_comments(text: str) -> list[str]:
    """Strip leading `# ...` comment lines and blank lines before first code/docstring line."""
    lines = text.splitlines()
    idx = 0
    while idx < len(lines):
        stripped = lines[idx].strip()
        if not stripped or stripped.startswith("#"):
            idx += 1
        else:
            break
    return lines[idx:]


def _format_rel_label(path: Path, workshop_dir: Path | None) -> str:
    if workshop_dir is not None:
        try:
            return path.resolve().relative_to(workshop_dir.resolve()).as_posix()
        except ValueError:
            pass
    return path.name


def compute_agent_diff(
    cur_agent: Path,
    prev_agent: Path | None,
    *,
    workshop_dir: Path | None = None,
) -> str:
    """Compute a unified diff (n=2) between `prev_agent` and `cur_agent` excluding license headers."""
    cur_lines = _strip_leading_license_comments(cur_agent.read_text(encoding="utf-8"))
    if prev_agent is None:
        prev_lines: list[str] = []
        from_label = "/dev/null"
    else:
        prev_lines = _strip_leading_license_comments(prev_agent.read_text(encoding="utf-8"))
        from_label = _format_rel_label(prev_agent, workshop_dir)
    to_label = _format_rel_label(cur_agent, workshop_dir)
    diff_lines = list(
        difflib.unified_diff(
            prev_lines,
            cur_lines,
            fromfile=from_label,
            tofile=to_label,
            lineterm="",
            n=2,
        )
    )
    return "\n".join(diff_lines)


def _normalize_diff_payload(diff_text: str) -> str:
    body = diff_text.strip()
    return body if body else NO_CHANGES_PLACEHOLDER


def _render_anchored_block(diff_text: str) -> str:
    payload = _normalize_diff_payload(diff_text)
    return f"{DIFF_START_MARKER}\n```diff\n{payload}\n```\n{DIFF_END_MARKER}"


def _module_sort_key(mod_dir: Path) -> tuple[int, str]:
    m = ADK_CURRICULUM_MODULE_RE.match(mod_dir.name)
    return (int(m.group(1)) if m else 0, mod_dir.name)


def _lesson_sort_key(lesson_dir: Path) -> tuple[int, int, str]:
    m = ADK_LESSON_DIR_RE.match(lesson_dir.name)
    if m:
        return (int(m.group(1)), int(m.group(2)), lesson_dir.name)
    return (0, 0, lesson_dir.name)


def _discover_agent_lessons(wdir: Path) -> list[tuple[Path, Path]]:
    """Return sorted `(mod_dir, lesson_dir)` pairs for curriculum lessons containing `agent.py`."""
    if not wdir.is_dir():
        return []
    discovered: list[tuple[Path, Path]] = []
    for mod_dir in sorted(wdir.iterdir(), key=_module_sort_key):
        if not mod_dir.is_dir() or not ADK_CURRICULUM_MODULE_RE.match(mod_dir.name):
            continue
        for lesson_dir in sorted(mod_dir.iterdir(), key=_lesson_sort_key):
            if (
                lesson_dir.is_dir()
                and ADK_LESSON_DIR_RE.match(lesson_dir.name)
                and (lesson_dir / "agent.py").is_file()
            ):
                discovered.append((mod_dir, lesson_dir))
    return discovered


def _resolve_baseline(
    lesson_dir: Path,
    readme_text: str,
    default_prev: Path | None,
) -> tuple[Path | None, str | None]:
    """Return `(baseline_agent_path_or_none, error_message_or_none)`."""
    m = DIFF_BASE_RE.search(readme_text)
    if not m:
        return default_prev, None
    raw_ref = m.group(1).strip()
    if raw_ref.lower() == "none":
        return None, None
    candidate = (lesson_dir / raw_ref).resolve()
    if candidate.is_dir():
        candidate = candidate / "agent.py"
    if not candidate.is_file():
        return None, f"adk-diff-base target does not exist: {raw_ref!r} (resolved {candidate})"
    return candidate, None


def _matches_lesson_filter(wdir: Path, lesson_dir: Path, lesson_filter: str | None) -> bool:
    if not lesson_filter:
        return True
    norm_filter = lesson_filter.strip().strip("/")
    rel = lesson_dir.relative_to(wdir).as_posix()
    return rel == norm_filter or lesson_dir.name == norm_filter or rel.endswith(f"/{norm_filter}")


def _find_what_changed_section(readme_text: str) -> tuple[int, int, int] | None:
    """Return `(heading_start_offset, heading_end_offset, section_end_offset)` for `## What Changed`."""
    lines = readme_text.splitlines(keepends=True)
    offset = 0
    heading_start: int | None = None
    heading_end: int | None = None
    in_fence = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith(("```", "~~~")):
            in_fence = not in_fence
        if not in_fence:
            if heading_start is None:
                if WHAT_CHANGED_HEADING_RE.match(line.rstrip("\r\n")):
                    heading_start = offset
                    heading_end = offset + len(line)
            elif NEXT_H2_RE.match(line):
                assert heading_end is not None
                return heading_start, heading_end, offset
        offset += len(line)
    if heading_start is not None and heading_end is not None:
        return heading_start, heading_end, len(readme_text)
    return None


def _extract_existing_diff(readme_text: str) -> tuple[str | None, int | None]:
    """Extract existing diff payload and 1-based line number from anchored block or `## What Changed`."""
    start_idx = readme_text.find(DIFF_START_MARKER)
    if start_idx != -1:
        end_idx = readme_text.find(DIFF_END_MARKER, start_idx + len(DIFF_START_MARKER))
        if end_idx != -1:
            region = readme_text[start_idx:end_idx]
            lineno = readme_text.count("\n", 0, start_idx) + 1
            m = DIFF_FENCE_RE.search(region)
            if m:
                return m.group(1).strip(), lineno
            return "", lineno

    sec = _find_what_changed_section(readme_text)
    if sec is None:
        return None, None
    _, heading_end, sec_end = sec
    sec_body = readme_text[heading_end:sec_end]
    m = DIFF_FENCE_RE.search(sec_body)
    if not m:
        return None, readme_text.count("\n", 0, heading_end) + 1
    lineno = readme_text.count("\n", 0, heading_end + m.start()) + 1
    return m.group(1).strip(), lineno


def _validate_diff_markers(readme_text: str) -> tuple[str | None, int | None]:
    """Validate anchored diff marker counts and ordering; return `(error_msg, 1-based lineno)`."""
    start_count = readme_text.count(DIFF_START_MARKER)
    end_count = readme_text.count(DIFF_END_MARKER)
    if start_count == 0 and end_count == 0:
        return None, None
    if start_count > 1:
        first_start = readme_text.find(DIFF_START_MARKER)
        dup_start = readme_text.find(DIFF_START_MARKER, first_start + len(DIFF_START_MARKER))
        line_ref = readme_text.count("\n", 0, dup_start) + 1
        return f"Duplicate {DIFF_START_MARKER!r} marker ({start_count} occurrences)", line_ref
    if end_count > 1:
        first_end = readme_text.find(DIFF_END_MARKER)
        dup_end = readme_text.find(DIFF_END_MARKER, first_end + len(DIFF_END_MARKER))
        line_ref = readme_text.count("\n", 0, dup_end) + 1
        return f"Duplicate {DIFF_END_MARKER!r} marker ({end_count} occurrences)", line_ref
    start_idx = readme_text.find(DIFF_START_MARKER)
    end_idx = readme_text.find(DIFF_END_MARKER)
    if start_count == 1 and end_count == 0:
        line_ref = readme_text.count("\n", 0, start_idx) + 1
        return (
            f"Unclosed {DIFF_START_MARKER!r} marker without matching {DIFF_END_MARKER!r}",
            line_ref,
        )
    if start_count == 0 and end_count == 1:
        line_ref = readme_text.count("\n", 0, end_idx) + 1
        return (
            f"Unexpected {DIFF_END_MARKER!r} marker without matching {DIFF_START_MARKER!r}",
            line_ref,
        )
    if end_idx < start_idx:
        line_ref = readme_text.count("\n", 0, end_idx) + 1
        return (
            f"Unclosed {DIFF_START_MARKER!r} marker (matching {DIFF_END_MARKER!r} appears before it)",
            line_ref,
        )
    return None, None


def _update_readme_with_diff(readme_text: str, diff_text: str) -> str | None:
    """Return updated README text with anchored diff block, or None if `## What Changed` is missing."""
    marker_err, _ = _validate_diff_markers(readme_text)
    if marker_err is not None:
        raise ValueError(marker_err)
    rendered = _render_anchored_block(diff_text)
    start_idx = readme_text.find(DIFF_START_MARKER)
    if start_idx != -1:
        end_idx = readme_text.find(DIFF_END_MARKER, start_idx + len(DIFF_START_MARKER))
        return readme_text[:start_idx] + rendered + readme_text[end_idx + len(DIFF_END_MARKER) :]

    sec = _find_what_changed_section(readme_text)
    if sec is None:
        return None
    _, heading_end, sec_end = sec
    sec_body = readme_text[heading_end:sec_end]
    m = DIFF_FENCE_RE.search(sec_body)
    if m:
        new_sec_body = sec_body[: m.start()] + rendered + sec_body[m.end() :]
        return readme_text[:heading_end] + new_sec_body + readme_text[sec_end:]

    trimmed_body = sec_body.lstrip("\r\n")
    sep_after = "\n\n" if trimmed_body else "\n"
    return readme_text[:heading_end] + "\n" + rendered + sep_after + trimmed_body + readme_text[sec_end:]


def _iter_lesson_baselines(
    wdir: Path,
    *,
    lesson_filter: str | None = None,
) -> list[tuple[Path, Path | None, str | None]]:
    """Return `[(lesson_dir, baseline_agent_path, baseline_error), ...]` preserving sequential order."""
    lessons = _discover_agent_lessons(wdir)
    out: list[tuple[Path, Path | None, str | None]] = []
    prev_agent: Path | None = None
    prev_is_appendix = False

    for mod_dir, lesson_dir in lessons:
        is_appendix = mod_dir.name.startswith("m90_")
        default_prev = None if (is_appendix and not prev_is_appendix) else prev_agent
        readme_path = lesson_dir / "README.md"
        readme_text = readme_path.read_text(encoding="utf-8") if readme_path.is_file() else ""
        baseline, base_err = _resolve_baseline(lesson_dir, readme_text, default_prev)
        if _matches_lesson_filter(wdir, lesson_dir, lesson_filter):
            out.append((lesson_dir, baseline, base_err))
        prev_agent = lesson_dir / "agent.py"
        prev_is_appendix = is_appendix

    return out


def check_workshop_diffs(wdir: Path, *, lesson_filter: str | None = None) -> list[str]:
    """Verify every lesson README's `## What Changed` diff matches its `agent.py` progression."""
    errors: list[str] = []
    for lesson_dir, baseline, base_err in _iter_lesson_baselines(wdir, lesson_filter=lesson_filter):
        readme_path = lesson_dir / "README.md"
        if base_err:
            errors.append(f"{readme_path}:1: {base_err}")
            continue
        if not readme_path.is_file():
            errors.append(f"{readme_path}:1: Missing lesson README.md")
            continue
        readme_text = readme_path.read_text(encoding="utf-8")
        marker_err, marker_line = _validate_diff_markers(readme_text)
        if marker_err is not None:
            errors.append(f"{readme_path}:{marker_line or 1}: {marker_err}")
            continue
        expected = _normalize_diff_payload(
            compute_agent_diff(lesson_dir / "agent.py", baseline, workshop_dir=wdir)
        )
        existing, lineno = _extract_existing_diff(readme_text)
        if existing is None:
            line_ref = lineno or 1
            errors.append(
                f"{readme_path}:{line_ref}: Missing ```diff``` block in '## What Changed' "
                "(run tools/adk_lesson_diff.py --write)"
            )
            continue
        if existing.strip() != expected.strip():
            line_ref = lineno or 1
            errors.append(
                f"{readme_path}:{line_ref}: '## What Changed' diff block is out of sync with agent.py "
                "(run tools/adk_lesson_diff.py --write)"
            )
    return errors


def write_workshop_diffs(wdir: Path, *, lesson_filter: str | None = None) -> int:
    """Update every lesson README's `## What Changed` diff block in place. Returns count modified."""
    updated_count = 0
    for lesson_dir, baseline, base_err in _iter_lesson_baselines(wdir, lesson_filter=lesson_filter):
        if base_err:
            raise ValueError(f"{lesson_dir / 'README.md'}: {base_err}")
        readme_path = lesson_dir / "README.md"
        if not readme_path.is_file():
            continue
        original = readme_path.read_text(encoding="utf-8")
        diff_text = compute_agent_diff(lesson_dir / "agent.py", baseline, workshop_dir=wdir)
        try:
            updated = _update_readme_with_diff(original, diff_text)
        except ValueError as exc:
            raise ValueError(f"{readme_path}: {exc}") from exc
        if updated is None:
            raise ValueError(f"{readme_path}: Missing '## What Changed' heading")
        if updated != original:
            readme_path.write_text(updated, encoding="utf-8")
            updated_count += 1
    return updated_count


def _resolve_workshop_dirs(workshop_arg: str) -> list[Path]:
    if workshop_arg == "all":
        return [REPO_ROOT / "workshops" / slug for slug in ADK_WORKSHOPS]
    candidate = Path(workshop_arg)
    if candidate.is_dir():
        return [candidate.resolve()]
    slug = workshop_arg.removeprefix("workshops/").strip("/")
    return [REPO_ROOT / "workshops" / slug]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate or verify lesson-to-lesson agent.py diffs inside ADK lesson README.md files."
    )
    parser.add_argument(
        "--workshop",
        required=True,
        help="ADK workshop slug (e.g. google-adk-basics), path, or 'all'.",
    )
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--check",
        action="store_true",
        help="Verify README diffs match agent.py progression (default).",
    )
    mode_group.add_argument(
        "--write",
        action="store_true",
        help="Update anchored diff blocks in lesson README.md files.",
    )
    parser.add_argument(
        "--lesson",
        default=None,
        help="Optional relative lesson path (e.g. m01_agent_foundations/l01_2_tool_agent).",
    )
    args = parser.parse_args(argv)

    wdirs = _resolve_workshop_dirs(args.workshop)
    if args.write:
        total_updated = 0
        for wdir in wdirs:
            if not wdir.is_dir():
                print(f"[FAIL] Workshop directory does not exist: {wdir}", file=sys.stderr)
                return 1
            try:
                total_updated += write_workshop_diffs(wdir, lesson_filter=args.lesson)
            except ValueError as exc:
                print(f"[FAIL] {exc}", file=sys.stderr)
                return 1
        print(f"[OK] Updated {total_updated} lesson README diff block(s).")
        return 0

    all_errors: list[str] = []
    for wdir in wdirs:
        if not wdir.is_dir():
            all_errors.append(f"{wdir}: Workshop directory does not exist")
            continue
        all_errors.extend(check_workshop_diffs(wdir, lesson_filter=args.lesson))

    if all_errors:
        for err in all_errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        return 1

    print("[OK] All ADK lesson README diffs match agent.py progression.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
