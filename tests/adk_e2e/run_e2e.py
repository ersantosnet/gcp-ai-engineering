#!/usr/bin/env python3
# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Standalone CLI runner for the 4-tier opaque-box Google ADK E2E test suite.

Examples:
  python3 tests/adk_e2e/run_e2e.py --tier all --phase 0
  python3 tests/adk_e2e/run_e2e.py --tier 1 --phase 3 --exact-phase
  python3 tests/adk_e2e/run_e2e.py --tier all --feature F03
  python3 tests/adk_e2e/run_e2e.py --tier 1 -- -k T1_F01
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

SUITE_DIR = Path(__file__).resolve().parent
REPO_ROOT = SUITE_DIR.parent.parent

TIER_FILES: dict[str, Path] = {
    "1": SUITE_DIR / "suite_tier1_features.py",
    "2": SUITE_DIR / "suite_tier2_boundaries.py",
    "3": SUITE_DIR / "suite_tier3_cross_feature.py",
    "4": SUITE_DIR / "suite_tier4_scenarios.py",
}


def resolve_pytest_python() -> Path:
    """Prefer `tools/.venv/bin/python` when available, otherwise fall back to `sys.executable`."""
    tools_py = REPO_ROOT / "tools" / ".venv" / "bin" / "python"
    return tools_py if tools_py.is_file() else Path(sys.executable)


def build_phase_marker_expr(phase: str, exact_phase: bool) -> str | None:
    """Construct pytest `-m` marker expression for cumulative or exact phase filtering."""
    if phase == "all":
        return None
    target_phase = int(phase)
    if exact_phase:
        return f"phase{target_phase}"
    return " or ".join(f"phase{idx}" for idx in range(target_phase + 1))


def build_parser() -> argparse.ArgumentParser:
    """Build argument parser matching the `run_e2e.py` CLI contract."""
    parser = argparse.ArgumentParser(
        prog="run_e2e.py",
        description="Run the 4-tier opaque-box Google ADK workshops E2E test suite.",
    )
    parser.add_argument(
        "--tier",
        choices=("1", "2", "3", "4", "all"),
        default="all",
        help="Tier to execute (1, 2, 3, 4, or all; default: all).",
    )
    parser.add_argument(
        "--phase",
        choices=("0", "1", "2", "3", "4", "5", "all"),
        default="all",
        help="Progressive readiness phase cutoff (0..5 or all; default: all).",
    )
    parser.add_argument(
        "--exact-phase",
        action="store_true",
        help="Run only tests marked for --phase N rather than cumulative phase0..phaseN.",
    )
    parser.add_argument(
        "--feature",
        action="append",
        default=[],
        help="Optional repeatable feature ID filter (e.g., --feature F03).",
    )
    parser.add_argument(
        "--junitxml",
        type=Path,
        default=None,
        help="Optional output path for JUnit XML test report.",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable verbose pytest output (-vv).",
    )
    return parser


_PYTEST_VALUE_FLAGS: frozenset[str] = frozenset(
    {"-k", "-o", "-p", "-W", "-c", "--rootdir", "--junitxml", "--basetemp", "--adk-feature"}
)


def extract_passthrough_markers(
    passthrough: Sequence[str],
) -> tuple[list[str], list[str], str | None]:
    """Separate pytest `-m` marker expressions from `passthrough` without disturbing other flags."""
    kept: list[str] = []
    m_exprs: list[str] = []
    i = 0
    while i < len(passthrough):
        tok = passthrough[i]
        if tok in _PYTEST_VALUE_FLAGS:
            kept.append(tok)
            if i + 1 < len(passthrough):
                kept.append(passthrough[i + 1])
                i += 2
            else:
                i += 1
        elif tok == "-m":
            if i + 1 >= len(passthrough) or not passthrough[i + 1].strip():
                return kept, m_exprs, "ERROR: Passthrough -m flag requires a non-empty marker expression."
            m_exprs.append(passthrough[i + 1].strip())
            i += 2
        elif tok.startswith("-m") and not tok.startswith("--") and len(tok) > 2:
            val = tok[2:]
            if val.startswith("="):
                val = val[1:]
            if not val.strip():
                return kept, m_exprs, "ERROR: Passthrough -m flag requires a non-empty marker expression."
            m_exprs.append(val.strip())
            i += 1
        else:
            kept.append(tok)
            i += 1
    return kept, m_exprs, None


def combine_marker_expressions(
    phase_expr: str | None,
    user_m_exprs: Sequence[str],
) -> str | None:
    """Combine `--phase` marker expression and any passthrough `-m` filters with logical `and`."""
    parts: list[str] = []
    if phase_expr:
        parts.append(f"({phase_expr})")
    for expr in user_m_exprs:
        cleaned = expr.strip()
        if cleaned:
            parts.append(f"({cleaned})")
    if not parts:
        return None
    if len(parts) == 1 and phase_expr and not user_m_exprs:
        return phase_expr
    return " and ".join(parts)


def main(argv: Sequence[str] | None = None) -> int:
    """Parse CLI arguments and dispatch pytest against selected `suite_tier*.py` files."""
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    passthrough: list[str] = []
    if "--" in raw_argv:
        sep_idx = raw_argv.index("--")
        passthrough = raw_argv[sep_idx + 1 :]
        raw_argv = raw_argv[:sep_idx]

    parser = build_parser()
    args, unknown = parser.parse_known_args(raw_argv)
    if unknown:
        passthrough = [*unknown, *passthrough]

    selected_tiers = ("1", "2", "3", "4") if args.tier == "all" else (args.tier,)
    target_files: list[Path] = []
    missing_files: list[Path] = []
    for tier_id in selected_tiers:
        fpath = TIER_FILES[tier_id]
        if fpath.is_file():
            target_files.append(fpath)
        else:
            missing_files.append(fpath)

    if missing_files:
        missing_str = ", ".join(str(p) for p in missing_files)
        print(
            f"ERROR: Missing expected tier file(s) for --tier {args.tier}: {missing_str}",
            file=sys.stderr,
        )
        return 2
    if not target_files:
        print("ERROR: No suite_tier*.py files found under tests/adk_e2e/.", file=sys.stderr)
        return 2

    filtered_passthrough, user_m_exprs, m_err = extract_passthrough_markers(passthrough)
    if m_err is not None:
        print(m_err, file=sys.stderr)
        return 2

    py_bin = resolve_pytest_python()
    phase_expr = build_phase_marker_expr(args.phase, args.exact_phase)
    combined_marker = combine_marker_expressions(phase_expr, user_m_exprs)
    phase_desc = (
        "all phases"
        if phase_expr is None
        else (f"exact phase {args.phase}" if args.exact_phase else f"cumulative phases 0..{args.phase}")
    )
    feature_desc = f" | features={','.join(args.feature)}" if args.feature else ""
    extra_m_desc = f" | markers={combined_marker}" if user_m_exprs else ""
    print(
        f"[adk_e2e] tier={args.tier} | {phase_desc}{feature_desc}{extra_m_desc} | files={len(target_files)}",
        flush=True,
    )

    cmd: list[str] = [
        str(py_bin),
        "-m",
        "pytest",
        "-p",
        "no:cacheprovider",
        *(str(p) for p in target_files),
    ]
    if combined_marker is not None:
        cmd.extend(["-m", combined_marker])
    for feat in args.feature:
        cmd.extend(["--adk-feature", feat])
    if args.junitxml is not None:
        cmd.extend([f"--junitxml={args.junitxml}"])
    if args.verbose:
        cmd.append("-vv")
    cmd.extend(filtered_passthrough)

    env = os.environ.copy()
    env.update(
        {
            "OMP_NUM_THREADS": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "VECLIB_MAXIMUM_THREADS": "1",
            "NUMEXPR_NUM_THREADS": "1",
            "LOKY_MAX_CPU_COUNT": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "MPLBACKEND": "Agg",
        }
    )

    proc = subprocess.run(cmd, cwd=str(REPO_ROOT), env=env, check=False)
    return int(proc.returncode)


if __name__ == "__main__":
    raise SystemExit(main())
