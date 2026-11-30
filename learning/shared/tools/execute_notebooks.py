#!/usr/bin/env python3
"""Execute notebooks headlessly on fresh kernels and (optionally) save their outputs in place.

Used while authoring (to commit notebooks *with* outputs) and by the Q17 express check.

* Each notebook runs in its own process and kernel, with the working directory set to the
  notebook's folder, ``FAST_MODE=1`` by default and thread pools capped (``--threads``).
* Cells tagged ``raises-exception`` may fail (💥 Break-it labs); cells tagged ``skip-execution``
  are not run. Any other error fails the notebook.
* If a cell fails, the cells tagged ``cleanup`` that come after it still run (in order) before the
  failure is reported, so a ☁️ notebook that breaks halfway deletes what it created.
* ☁️ ``*scale_on_gcp*`` notebooks are skipped unless ``--include-cloud`` is given.
* Consecutive stream outputs are merged and widget state is stripped before saving (quality gate Q11).

Examples::

    uv run python shared/tools/execute_notebooks.py 01-exploratory-data-analysis --jobs 4
    uv run python shared/tools/execute_notebooks.py 06-attention-and-transformers/04_*.ipynb --no-save
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import time
import traceback
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import REPO_ROOT, find_notebooks, kernel_env  # noqa: E402

CLEANUP_TAG = "cleanup"


def _is_comment_only_license_cell(cell: dict) -> bool:
    """Return True if ``cell`` is a ``license``-tagged code cell with only ``#`` comment/blank lines."""
    if cell.get("cell_type") != "code":
        return False
    tags = (cell.get("metadata") or {}).get("tags") or []
    if "license" not in tags:
        return False
    raw = cell.get("source", "")
    text = "".join(raw) if isinstance(raw, list) else str(raw)
    return not any(ln.strip() and not ln.lstrip().startswith("#") for ln in text.splitlines())


def _build_prefix_patterns(
    repo_root: Path | str | None,
    extra_prefixes: Sequence[str | Path],
) -> list[tuple[str, re.Pattern[str]]]:
    raw_items: list[str] = []
    if repo_root is not None:
        raw_items.append(str(repo_root))
    else:
        raw_items.append(str(REPO_ROOT))
        raw_items.append(str(Path(__file__).absolute().parents[3]))
    raw_items.extend(str(p) for p in extra_prefixes if p)

    home_str = os.path.expanduser("~").rstrip("/")
    expanded: set[str] = set()
    for raw in raw_items:
        norm = raw.rstrip("/")
        if not norm or norm == "/":
            continue
        expanded.add(norm)
        if norm == "~" and home_str:
            expanded.add(home_str)
        elif norm.startswith("~/") and home_str:
            expanded.add(f"{home_str}/{norm[2:]}")
        else:
            resolved = str(Path(norm).resolve()).rstrip("/")
            if resolved and resolved != "/":
                expanded.add(resolved)
            for candidate in (norm, resolved):
                if home_str and candidate == home_str:
                    expanded.add("~")
                elif home_str and candidate.startswith(home_str + "/"):
                    expanded.add("~/" + candidate[len(home_str) + 1 :])

    ordered = sorted(expanded, key=len, reverse=True)
    return [
        (prefix + "/", re.compile(re.escape(prefix) + r"(?![-A-Za-z0-9_.])"))
        for prefix in ordered
    ]


def _scrub_text(text: str, patterns: list[tuple[str, re.Pattern[str]]]) -> tuple[str, int]:
    hits = 0
    out = text
    for slash_prefix, bare_re in patterns:
        if slash_prefix in out:
            hits += out.count(slash_prefix)
            out = out.replace(slash_prefix, "")
        out, n_bare = bare_re.subn(".", out)
        hits += n_bare
    return out, hits


def scrub_local_paths(
    nb: dict,
    *,
    repo_root: Path | str | None = None,
    extra_prefixes: Sequence[str | Path] = (),
) -> int:
    """Strip ``repo_root`` and ``extra_prefixes`` (absolute and ``~`` forms) from code cell outputs.

    Rewrites ``stream["text"]``, ``error["evalue"]`` and ``error["traceback"]``, and
    ``data["text/plain"]`` in place without modifying ``cell["source"]`` or ``execution_count``.
    Returns the total number of stripped path occurrences.
    """
    patterns = _build_prefix_patterns(repo_root, extra_prefixes)
    if not patterns:
        return 0
    total_hits = 0
    for cell in nb.get("cells", []):
        if cell.get("cell_type") != "code":
            continue
        for out in cell.get("outputs") or []:
            otype = out.get("output_type")
            if otype == "stream" and "text" in out:
                val = out["text"]
                if isinstance(val, list):
                    new_list: list[str] = []
                    for item in val:
                        s_item, n = _scrub_text(str(item), patterns)
                        new_list.append(s_item)
                        total_hits += n
                    if new_list != val:
                        out["text"] = new_list
                elif isinstance(val, str):
                    s_val, n = _scrub_text(val, patterns)
                    if n:
                        out["text"] = s_val
                        total_hits += n
            elif otype == "error":
                ev = out.get("evalue")
                if isinstance(ev, str):
                    s_ev, n = _scrub_text(ev, patterns)
                    if n:
                        out["evalue"] = s_ev
                        total_hits += n
                tb = out.get("traceback")
                if isinstance(tb, list):
                    new_tb: list[str] = []
                    for frame in tb:
                        s_frame, n = _scrub_text(str(frame), patterns)
                        new_tb.append(s_frame)
                        total_hits += n
                    if new_tb != tb:
                        out["traceback"] = new_tb
            data = out.get("data")
            if isinstance(data, dict) and "text/plain" in data:
                tp = data["text/plain"]
                if isinstance(tp, list):
                    new_tp: list[str] = []
                    for item in tp:
                        s_item, n = _scrub_text(str(item), patterns)
                        new_tp.append(s_item)
                        total_hits += n
                    if new_tp != tp:
                        data["text/plain"] = new_tp
                elif isinstance(tp, str):
                    s_tp, n = _scrub_text(tp, patterns)
                    if n:
                        data["text/plain"] = s_tp
                        total_hits += n
    return total_hits


async def _execute_with_cleanup(client) -> None:
    """Run every cell like ``NotebookClient.execute``; when a cell fails, still run the later cells
    tagged ``cleanup`` (each one guarded), then re-raise the original error."""
    from nbclient.util import ensure_async

    client.reset_execution_trackers()
    async with client.async_setup_kernel():
        msg_id = await ensure_async(client.kc.kernel_info())
        info_msg = await client.async_wait_for_reply(msg_id)
        if info_msg is not None and "language_info" in info_msg["content"]:
            client.nb.metadata["language_info"] = info_msg["content"]["language_info"]
        failed_at = None
        try:
            for index, cell in enumerate(client.nb.cells):
                if _is_comment_only_license_cell(cell):
                    cell["outputs"] = []
                    cell["execution_count"] = None
                    continue
                failed_at = index
                await client.async_execute_cell(cell, index, execution_count=client.code_cells_executed + 1)
            failed_at = None
        finally:
            if failed_at is not None:
                for index, cell in enumerate(client.nb.cells):
                    if index > failed_at and CLEANUP_TAG in (cell.get("metadata") or {}).get("tags", []):
                        print(f"    ↪ running cleanup cell {index} after the failure in cell {failed_at}", flush=True)
                        try:
                            await client.async_execute_cell(cell, index,
                                                            execution_count=client.code_cells_executed + 1)
                        except Exception as err:  # noqa: BLE001 - keep going: every cleanup cell gets its chance
                            print(f"    ⚠️ cleanup cell {index} failed too: {str(err)[-500:]}", flush=True)


def execute_one(
    nb_path: str,
    *,
    timeout: int,
    fast_mode: bool,
    threads: int,
    save: bool,
    artifacts_dir: str | None = None,
    downloads_dir: str | None = None,
    learning_root: str | None = None,
    strip_prefixes: Sequence[str] = (),
) -> dict:
    """Run one notebook; returns a result dict (never raises)."""
    import nbformat
    from nbclient import NotebookClient
    from nbclient.exceptions import CellExecutionError, CellTimeoutError
    from nbclient.util import run_sync
    from traitlets.config import Config

    path = Path(nb_path)
    prev_env = dict(os.environ)
    startup_timeout = min(max(timeout, 120), 300)
    with tempfile.TemporaryDirectory(prefix="learnkit-jupyter-") as tmp_rt:
        runtime_dir = Path(tmp_rt) / "runtime"
        ipython_dir = Path(tmp_rt) / "ipython"
        runtime_dir.mkdir(parents=True, exist_ok=True)
        ipython_dir.mkdir(parents=True, exist_ok=True)
        env = kernel_env(fast_mode=fast_mode, threads=threads,
                         artifacts_dir=Path(artifacts_dir) if artifacts_dir else None,
                         downloads_dir=Path(downloads_dir) if downloads_dir else None,
                         learning_root=Path(learning_root) if learning_root else None)
        env["JUPYTER_RUNTIME_DIR"] = str(runtime_dir)
        env["IPYTHONDIR"] = str(ipython_dir)
        km_config = Config({"ConnectionFileMixin": {"connection_file": str(runtime_dir / "kernel.json")}})
        try:
            os.environ.clear()
            os.environ.update(env)  # kernels inherit this process's environment
            nb = nbformat.read(path, as_version=4)
            client = NotebookClient(
                nb, timeout=timeout, startup_timeout=startup_timeout, kernel_name="python3",
                allow_errors=False, coalesce_streams=True,
                resources={"metadata": {"path": str(path.parent)}}, record_timing=False,
                config=km_config,
            )
            start = time.perf_counter()
            status, error = "passed", None
            try:
                run_sync(_execute_with_cleanup)(client)
            except (CellExecutionError, CellTimeoutError) as err:
                status, error = "failed", str(err)[-4000:]
            except Exception as err:  # noqa: BLE001 - report kernel/start-up failures as notebook failures
                status, error = "failed", "".join(traceback.format_exception(err))[-4000:]
            seconds = time.perf_counter() - start
        finally:
            os.environ.clear()
            os.environ.update(prev_env)
    nb.metadata.pop("widgets", None)
    scrub_local_paths(nb, repo_root=REPO_ROOT, extra_prefixes=strip_prefixes)
    if save and status == "passed":
        nbformat.write(nb, path)
    size_kb = path.stat().st_size / 1024
    return {"notebook": str(path), "status": status, "seconds": round(seconds, 1), "size_kb": round(size_kb, 1), "error": error}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", help="notebooks and/or folders")
    ap.add_argument("--jobs", type=int, default=2, help="notebooks executed in parallel")
    ap.add_argument("--threads", type=int, default=2, help="BLAS/OpenMP threads per kernel")
    ap.add_argument("--timeout", type=int, default=900, help="per-cell timeout in seconds")
    ap.add_argument("--full", action="store_true", help="run with FAST_MODE=0")
    ap.add_argument("--no-save", action="store_true", help="do not write outputs back to the notebooks")
    ap.add_argument("--include-cloud", action="store_true", help="also run ☁️ *scale_on_gcp* notebooks")
    ap.add_argument("--artifacts-dir", help="override LEARNKIT_ARTIFACTS_DIR (e.g. an empty temp dir)")
    ap.add_argument("--report", type=Path, help="write a JSON report here")
    ap.add_argument(
        "--strip-prefix",
        action="append",
        default=[],
        metavar="PREFIX",
        help="additional local path prefix to strip from outputs (repeatable)",
    )
    ap.add_argument(
        "--scrub-only",
        action="store_true",
        help="scrub local paths from saved notebook outputs in place (including ☁️ notebooks) without executing kernels",
    )
    args = ap.parse_args(argv)

    if args.scrub_only:
        import nbformat

        notebooks = find_notebooks(args.paths, include_cloud=True)
        if not notebooks:
            print("No notebooks found.")
            return 1
        scrubbed_files = 0
        scrubbed_hits = 0
        results = []
        for nb_path in notebooks:
            nb = nbformat.read(nb_path, as_version=4)
            hits = scrub_local_paths(nb, repo_root=REPO_ROOT, extra_prefixes=args.strip_prefix)
            if hits > 0 and not args.no_save:
                nbformat.write(nb, nb_path)
            if hits > 0:
                scrubbed_files += 1
                scrubbed_hits += hits
            results.append({
                "notebook": str(nb_path),
                "status": "scrubbed" if hits > 0 else "unchanged",
                "replacements": hits,
                "size_kb": round(nb_path.stat().st_size / 1024, 1),
            })
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(json.dumps(results, indent=2), encoding="utf-8")
        print(f"Scrubbed {scrubbed_files} of {len(notebooks)} notebook(s) ({scrubbed_hits} path(s) stripped).")
        return 0

    notebooks = find_notebooks(args.paths, include_cloud=args.include_cloud)
    if not notebooks:
        print("No notebooks found.")
        return 1
    print(f"Executing {len(notebooks)} notebook(s) with {args.jobs} job(s), FAST_MODE={'0' if args.full else '1'} ...")
    results = []
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        futures = {
            pool.submit(
                execute_one,
                str(nb),
                timeout=args.timeout,
                fast_mode=not args.full,
                threads=args.threads,
                save=not args.no_save,
                artifacts_dir=args.artifacts_dir,
                strip_prefixes=tuple(args.strip_prefix),
            ): nb
            for nb in notebooks
        }
        for fut in as_completed(futures):
            res = fut.result()
            results.append(res)
            icon = "✅" if res["status"] == "passed" else "❌"
            print(f"{icon} {res['seconds']:7.1f}s {res['size_kb']:8.1f} KB  {Path(res['notebook']).name}", flush=True)
            if res["error"]:
                print("    " + res["error"].replace("\n", "\n    ")[-2500:], flush=True)
    results.sort(key=lambda r: r["notebook"])
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(results, indent=2), encoding="utf-8")
    failed = [r for r in results if r["status"] != "passed"]
    print(f"\n{len(results) - len(failed)} passed, {len(failed)} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
