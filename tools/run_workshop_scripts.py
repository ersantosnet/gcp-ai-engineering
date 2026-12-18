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
"""Unified Workshop Script Runner (`tools/run_workshop_scripts.py`).

Features:
- Caps `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, and `LOKY_MAX_CPU_COUNT=1`
  to prevent CPU/BLAS oversubscription during parallel runs.
- Treats `NotImplementedError` in `exercise.py` (or legacy `exercise_and_solution.py` stubs in `machine-learning`)
  as an expected `EXERCISE_STUB` status.
- Captures `DeprecationWarning`s raised from lesson files.
- Writes a structured JSON report when `--json-report` is specified.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
GIT_BIN = shutil.which("git") or "/usr/bin/git"

DEPRECATION_RE = re.compile(r"(?<![^\s:])([^\s:]+:\d+: DeprecationWarning: .+)")


def resolve_workshop_python(workshop_dir: Path) -> str:
    venv_py = workshop_dir / ".venv" / "bin" / "python"
    if venv_py.exists():
        return str(venv_py)
    shared_venv_py = workshop_dir.parent / ".venv" / "bin" / "python"
    if shared_venv_py.exists():
        return str(shared_venv_py)
    tools_venv_py = Path(__file__).resolve().parent / ".venv" / "bin" / "python"
    if tools_venv_py.exists():
        return str(tools_venv_py)
    return sys.executable


def discover_scripts(workshop_dir: Path) -> list[tuple[Path, list[str], bool]]:
    """Return list of `(script_path, extra_args, is_exercise_stub_allowed)` for `workshop_dir`."""
    wname = workshop_dir.name
    out = subprocess.check_output(  # noqa: S603, RUF100
        [GIT_BIN, "ls-files", "--cached", "--others", "--exclude-standard", f"workshops/{wname}"],
        cwd=REPO_ROOT,
        text=True,
    ).splitlines()
    py_files = sorted(
        REPO_ROOT / f
        for f in out
        if f.endswith(".py")
        and (REPO_ROOT / f).exists()
        and "/data/" not in f
        and not f.endswith("/main.py")
        and "/mlops_lab/" not in f
        and "/ma_lab/" not in f
        and "/spark_ml_lab/" not in f
        and "/bq_ai_lab/" not in f
        and "/lakehouse_lab/" not in f
        and "/kc_ai_lab/" not in f
        and "/okf_lab/" not in f
        and "/adk_agents/" not in f
        and "/skills/" not in f
        and "/infra/" not in f
        and "/shared_harness_lab/" not in f
        and "/harness_pack/" not in f
        and "/app/" not in f
        and "/arena/" not in f
        and "/tests/" not in f
        and "/scripts/" not in f
        and "/adk_lab/" not in f
        and "/studio/" not in f
        and "/console/" not in f
        and "/reference_app/" not in f
        and "/__init__.py" not in f
    )

    items: list[tuple[Path, list[str], bool]] = []
    for p in py_files:
        name = p.name
        if wname in {
            "bigquery-graph",
            "agent-platform-mlops",
            "ai-native-harness-engineering",
        }:
            if name == "demo.py":
                items.append((p, ["--dry-run"], False))
            elif name in {"solution.py", "exercise_and_solution.py"}:
                items.append((p, [], False))
            elif name == "exercise.py":
                items.append((p, [], True))
        elif wname in {
            "apache-spark-ml",
            "bigquery-ai-ml-bigframes",
            "gcp-lakehouse-architecture",
            "knowledge-catalog-conversational-ai",
        }:
            if name in {"demo.py", "solution.py", "grade.py"}:
                items.append((p, [], False))
            elif name == "exercise.py":
                items.append((p, [], True))
        elif wname == "open-knowledge-format":
            if name in {"demo.py", "solution.py"}:
                items.append((p, ["--dry-run"], False))
            elif name == "grade.py":
                items.append((p, ["--offline"], False))
            elif name == "exercise.py":
                items.append((p, [], True))
        elif wname == "machine-learning":
            if name in {"demo.py", "solution.py"}:
                items.append((p, [], False))
            elif name == "exercise.py":
                items.append((p, [], True))
            elif name == "exercise_and_solution.py":
                # In machine-learning prior to Phase 6 split, 7 files are exercise stubs
                items.append((p, [], True))
        elif wname.startswith("google-adk-"):
            is_upgraded_lesson = (
                (p.parent / "demo.py").is_file()
                or bool(re.match(r"^m\d{2}_", p.parent.name))
                or bool(re.match(r"^l\d{2}_\d+_", p.parent.name))
            )
            offline_args = ["--offline"] if is_upgraded_lesson else []
            if name == "demo.py":
                items.append((p, ["--offline"], False))
            elif name in {"solution.py", "grade.py", "verify_environment.py"}:
                items.append((p, offline_args, False))
            elif name == "agent_noweb.py":
                items.append((p, [], False))
            elif name == "exercise.py":
                items.append((p, [], True))
        elif wname == "model-armor":
            if name in {
                "demo.py",
                "solution.py",
                "grade.py",
                "setup_project.py",
                "create_workshop_templates.py",
                "verify_environment.py",
            }:
                items.append((p, ["--dry-run"], False))
            elif name == "exercise.py":
                items.append((p, [], True))
    return items


def run_one(
    py_bin: str,
    script_path: Path,
    extra_args: list[str],
    allow_not_implemented: bool,
    timeout_sec: int = 180,
) -> dict:
    env = os.environ.copy()
    env.update(
        {
            "OMP_NUM_THREADS": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "VECLIB_MAXIMUM_THREADS": "1",
            "NUMEXPR_NUM_THREADS": "1",
            "LOKY_MAX_CPU_COUNT": "1",
            "MPLBACKEND": "Agg",
            "MPLCONFIGDIR": tempfile.gettempdir(),
            "PYSPARK_PYTHON": py_bin,
            "PYSPARK_DRIVER_PYTHON": py_bin,
            "ADK_OFFLINE": env.get("ADK_OFFLINE", "1"),
        }
    )
    is_spark_cloud_ws = "apache-spark-ml" in script_path.parts
    is_bq_ai_ws = "bigquery-ai-ml-bigframes" in script_path.parts
    is_lakehouse_ws = "gcp-lakehouse-architecture" in script_path.parts
    is_kc_ai_ws = "knowledge-catalog-conversational-ai" in script_path.parts
    is_okf_ws = "open-knowledge-format" in script_path.parts
    is_adk_ws = any(part.startswith("google-adk-") for part in script_path.parts)
    tmp_ledger_path: Path | None = None
    if is_spark_cloud_ws:
        env.pop("SPARK_LOCAL_IP", None)
        if "SPARK_ML_LAB_LEDGER_PATH" not in os.environ:
            with tempfile.NamedTemporaryFile(
                prefix="spark_ml_script_ledger_",
                suffix=".json",
                delete=False,
            ) as tmp_f:
                tmp_ledger_path = Path(tmp_f.name)
            env["SPARK_ML_LAB_LEDGER_PATH"] = str(tmp_ledger_path)
    else:
        env["SPARK_LOCAL_IP"] = "127.0.0.1"
        if is_bq_ai_ws and "BQ_AI_LAB_LEDGER_PATH" not in os.environ:
            with tempfile.NamedTemporaryFile(
                prefix="bq_ai_script_ledger_",
                suffix=".json",
                delete=False,
            ) as tmp_f:
                tmp_ledger_path = Path(tmp_f.name)
            env["BQ_AI_LAB_LEDGER_PATH"] = str(tmp_ledger_path)
        elif is_lakehouse_ws and "LAKEHOUSE_LAB_LEDGER_PATH" not in os.environ:
            with tempfile.NamedTemporaryFile(
                prefix="lakehouse_script_ledger_",
                suffix=".json",
                delete=False,
            ) as tmp_f:
                tmp_ledger_path = Path(tmp_f.name)
            env["LAKEHOUSE_LAB_LEDGER_PATH"] = str(tmp_ledger_path)
        elif is_kc_ai_ws and "KC_AI_LAB_LEDGER_PATH" not in os.environ:
            with tempfile.NamedTemporaryFile(
                prefix="kc_ai_script_ledger_",
                suffix=".json",
                delete=False,
            ) as tmp_f:
                tmp_ledger_path = Path(tmp_f.name)
            env["KC_AI_LAB_LEDGER_PATH"] = str(tmp_ledger_path)
        elif is_okf_ws:
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            if "OKF_LAB_LEDGER_PATH" not in os.environ:
                with tempfile.NamedTemporaryFile(
                    prefix="okf_lab_script_ledger_",
                    suffix=".json",
                    delete=False,
                ) as tmp_f:
                    tmp_ledger_path = Path(tmp_f.name)
                env["OKF_LAB_LEDGER_PATH"] = str(tmp_ledger_path)
        elif is_adk_ws and "ADK_LAB_LEDGER_PATH" not in os.environ:
            with tempfile.NamedTemporaryFile(
                prefix="adk_lab_script_ledger_",
                suffix=".json",
                delete=False,
            ) as tmp_f:
                tmp_ledger_path = Path(tmp_f.name)
            env["ADK_LAB_LEDGER_PATH"] = str(tmp_ledger_path)
    cmd = [py_bin, "-W", "default::DeprecationWarning", str(script_path), *extra_args]
    t0 = time.monotonic()
    try:
        res = subprocess.run(  # noqa: S603, RUF100
            cmd,
            cwd=script_path.parent,
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            check=False,
        )
        elapsed = round(time.monotonic() - t0, 3)
        combined = (res.stderr or "") + "\n" + (res.stdout or "")
        deprecations = [
            m.group(1)
            for m in DEPRECATION_RE.finditer(res.stderr or "")
            if str(script_path.name) in m.group(1) or "workshops/" in m.group(1)
        ]
        fell_back = (
            script_path.name == "agent_noweb.py"
            and (
                ("Falling back" in (res.stdout or "") and "⚠️" in (res.stdout or ""))
                or "ℹ️ Live model turn skipped" in (res.stdout or "")
            )
        )
        if res.returncode == 0 and not fell_back:
            status = "PASS"
        elif allow_not_implemented and "NotImplementedError" in combined:
            status = "EXERCISE_STUB"
        else:
            status = "FAIL"
        return {
            "script": str(script_path.relative_to(REPO_ROOT)),
            "args": extra_args,
            "status": status,
            "returncode": res.returncode,
            "elapsed_sec": elapsed,
            "deprecation_warnings": deprecations,
            "output_tail": combined[-1200:] if status == "FAIL" else "",
        }
    except subprocess.TimeoutExpired:
        return {
            "script": str(script_path.relative_to(REPO_ROOT)),
            "args": extra_args,
            "status": "TIMEOUT",
            "returncode": -1,
            "elapsed_sec": timeout_sec,
            "deprecation_warnings": [],
            "output_tail": f"Timed out after {timeout_sec}s",
        }
    finally:
        if tmp_ledger_path is not None:
            for candidate in (tmp_ledger_path, Path(f"{tmp_ledger_path}.lock")):
                try:
                    candidate.unlink(missing_ok=True)
                except OSError:
                    pass


def run_workshop(workshop_name: str, workers: int = 4, timeout_sec: int = 180) -> dict:
    wdir = REPO_ROOT / (workshop_name if workshop_name.startswith("workshops/") else f"workshops/{workshop_name}")
    py_bin = resolve_workshop_python(wdir)
    items = discover_scripts(wdir)

    if wdir.name in {
        "apache-spark-ml",
        "bigquery-ai-ml-bigframes",
        "gcp-lakehouse-architecture",
        "knowledge-catalog-conversational-ai",
    }:
        workers = min(workers, 2)

    results: list[dict] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = [
            pool.submit(run_one, py_bin, spath, extra, allow_ni, timeout_sec)
            for spath, extra, allow_ni in items
        ]
        for fut in as_completed(futs):
            results.append(fut.result())

    results.sort(key=lambda r: r["script"])
    counts = {"PASS": 0, "EXERCISE_STUB": 0, "FAIL": 0, "TIMEOUT": 0}
    total_deprecations = 0
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
        total_deprecations += len(r["deprecation_warnings"])

    return {
        "workshop": wdir.name,
        "python": py_bin,
        "total_scripts": len(results),
        "counts": counts,
        "lesson_deprecation_warnings": total_deprecations,
        "results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Execute workshop scripts with thread caps and structured reporting.")
    parser.add_argument("--workshop", required=True, help="Workshop name (e.g. machine-learning) or 'all'")
    parser.add_argument("--workers", type=int, default=4, help="Max parallel processes")
    parser.add_argument("--timeout", type=int, default=180, help="Per-script timeout in seconds")
    parser.add_argument("--json-report", type=str, default=None, help="Optional path to write JSON report")
    args = parser.parse_args()

    workshops = (
        sorted(d.name for d in (REPO_ROOT / "workshops").iterdir() if d.is_dir() and not d.name.startswith(".") and d.name != "google-adk-shared")
        if args.workshop == "all"
        else [args.workshop]
    )

    reports = [run_workshop(w, workers=args.workers, timeout_sec=args.timeout) for w in workshops]
    if args.json_report:
        Path(args.json_report).write_text(json.dumps(reports if len(reports) > 1 else reports[0], indent=2) + "\n")

    failed = 0
    for rep in reports:
        c = rep["counts"]
        print(
            f"[{rep['workshop']}] total={rep['total_scripts']} PASS={c['PASS']} "
            f"EXERCISE_STUB={c['EXERCISE_STUB']} FAIL={c['FAIL']} TIMEOUT={c['TIMEOUT']} "
            f"deprecations={rep['lesson_deprecation_warnings']}"
        )
        for r in rep["results"]:
            if r["status"] in {"FAIL", "TIMEOUT"}:
                failed += 1
                print(f"  [FAIL] {r['script']} (rc={r['returncode']}):\n{r['output_tail']}", file=sys.stderr)

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
