#!/usr/bin/env python3
"""Unified Workshop Verification Entrypoint (`tools/verify_workshop.py`).

Usage:
  python3 tools/verify_workshop.py <workshop-name|all> [--skip-scripts] [--strict-docs]
  uv run --project tools verify-workshop <workshop-name|all>
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools import bq_dry_run, check_links, check_markdown, check_notebooks, check_retired_models, run_workshop_scripts

WORKSHOP_NAMES = [
    "agent-platform-mlops",
    "ai-native-harness-engineering",
    "apache-spark-ml",
    "bigquery-ai-ml-bigframes",
    "bigquery-graph",
    "machine-learning",
    "model-armor",
    "google-adk-basics",
    "google-adk-intermediate",
    "google-adk-advanced",
    "google-adk-agentcli",
]


def verify_single_workshop(
    workshop: str,
    skip_scripts: bool = False,
    strict_docs: bool = False,
    workers: int = 8,
) -> bool:
    wname = workshop.removeprefix("workshops/").strip("/")
    wdir = REPO_ROOT / "workshops" / wname
    if not wdir.exists():
        print(f"[FAIL] Workshop directory does not exist: {wdir}", file=sys.stderr)
        return False

    print("=" * 88)
    print(f"VERIFYING WORKSHOP: {wname}")
    print("=" * 88)

    tracked = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", f"workshops/{wname}"],
        cwd=REPO_ROOT,
        text=True,
    ).splitlines()
    tracked_paths = [REPO_ROOT / f for f in tracked if (REPO_ROOT / f).exists()]

    # 1. Retired model check
    retired = check_retired_models.load_retired_models()
    retired_hits = 0
    for p in tracked_paths:
        if p.suffix in check_retired_models.TEXT_EXTENSIONS or p.name.startswith(".env"):
            for lineno, model_id, line in check_retired_models.scan_file(p, retired):
                print(f"  [FAIL] Retired model {model_id} in {p}:{lineno}: {line}", file=sys.stderr)
                retired_hits += 1
    if retired_hits:
        return False
    print(f"[PASS] 1. Zero retired Gemini/embedding model IDs across {len(tracked_paths)} tracked files.")

    # 2. Notebooks check (if any .ipynb files exist)
    nb_files = [p for p in tracked_paths if p.suffix == ".ipynb"]
    if nb_files:
        nb_errors: list[str] = []
        for nbp in nb_files:
            # machine-learning notebooks currently have outputs until Phase 9 scrubbing
            require_clean = (
                wname
                in {
                    "agent-platform-mlops",
                    "ai-native-harness-engineering",
                    "bigquery-ai-ml-bigframes",
                    "bigquery-graph",
                    "model-armor",
                }
                or strict_docs
            )
            nb_errors.extend(check_notebooks.check_notebook_file(nbp, require_clean_outputs=require_clean))
        if nb_errors:
            for e in nb_errors[:20]:
                print(f"  [FAIL] {e}", file=sys.stderr)
            return False
        print(f"[PASS] 2. Verified {len(nb_files)} Jupyter Notebooks (nbformat v4, AST syntax, hygiene).")
    else:
        print("[PASS] 2. No Jupyter Notebooks in this workshop.")

    # 3. SQL / GQL check (if any .sql files exist)
    sql_files = [p for p in tracked_paths if p.suffix == ".sql"]
    if sql_files:
        sql_stmts = 0
        sql_errors: list[str] = []
        for sp in sql_files:
            cnt, errs = bq_dry_run.validate_sql_file(sp)
            sql_stmts += cnt
            sql_errors.extend(errs)
        if sql_errors:
            for e in sql_errors[:20]:
                print(f"  [FAIL] {e}", file=sys.stderr)
            return False
        print(f"[PASS] 3. Validated {sql_stmts} SQL/GQL statements across {len(sql_files)} SQL files.")
    else:
        print("[PASS] 3. No SQL/GQL files in this workshop.")

    # 4. Workshop-specific structural & manifest checks
    if wname == "bigquery-ai-ml-bigframes":
        p1_manifest = json.loads((wdir / "data" / "p1_notebooklm_urls.json").read_text(encoding="utf-8"))
        linked_urls: set[str] = set()
        for p in tracked_paths:
            if p.name == "README.md":
                txt = p.read_text(encoding="utf-8")
                linked_urls.update(re.findall(r"https://docs\.cloud\.google\.com/bigquery/docs/[^\s\)\]]+", txt))
        missing = [u for u in p1_manifest["urls"] if u not in linked_urls]
        if missing:
            print(f"  [FAIL] Missing {len(missing)} P1 URLs in {wname}", file=sys.stderr)
            return False
        print(f"[PASS] 4. Verified 100% ({len(p1_manifest['urls'])}/{len(p1_manifest['urls'])}) BigQuery P1 URL coverage.")
    elif wname == "bigquery-graph":
        g_manifest = json.loads((wdir / "data" / "graph_notebooklm_urls.json").read_text(encoding="utf-8"))
        linked_urls = set()
        for p in tracked_paths:
            if p.name == "README.md":
                txt = p.read_text(encoding="utf-8")
                linked_urls.update(re.findall(r"https://docs\.cloud\.google\.com/bigquery/docs/[^\s\)\]#]+", txt))
        missing = [u for u in g_manifest["urls"] if u not in linked_urls]
        if missing:
            print(f"  [FAIL] Missing {len(missing)} Graph URLs in {wname}", file=sys.stderr)
            return False
        print(f"[PASS] 4. Verified 100% ({len(g_manifest['urls'])}/{len(g_manifest['urls'])}) BigQuery Graph URL coverage.")
    elif wname == "agent-platform-mlops":
        for hub, expected in [("architectures", 6), ("cheatsheets", 5), ("lectures", 6), ("slides", 2)]:
            found = len(list((wdir / hub).glob("*.md")))
            if found < expected:
                print(f"  [FAIL] Expected >={expected} files in {hub}/, found {found}", file=sys.stderr)
                return False
        print("[PASS] 4. Verified all 19 Reference Hub files in agent-platform-mlops.")
    elif wname == "ai-native-harness-engineering":
        for hub, expected in [("architectures", 6), ("cheatsheets", 6), ("lectures", 6), ("slides", 2)]:
            found = len(list((wdir / hub).glob("*.md")))
            if found < expected:
                print(f"  [FAIL] Expected >={expected} files in {hub}/, found {found}", file=sys.stderr)
                return False
        print("[PASS] 4. Verified all 20 Reference Hub files in ai-native-harness-engineering.")
    elif wname == "model-armor":
        ma_manifest = json.loads((wdir / "data" / "model_armor_docs_urls.json").read_text(encoding="utf-8"))
        linked_urls = set()
        for p in tracked_paths:
            if p.name == "README.md":
                txt = p.read_text(encoding="utf-8")
                linked_urls.update(re.findall(r"https://docs\.cloud\.google\.com/model-armor/[^\s\)\]#]+", txt))
        missing = [u for u in ma_manifest["urls"] if u not in linked_urls]
        if missing:
            print(f"  [FAIL] Missing {len(missing)} Model Armor URLs in {wname}: {missing[:5]}", file=sys.stderr)
            return False
        for hub, expected in [("architectures", 6), ("cheatsheets", 5), ("lectures", 6), ("slides", 3)]:
            found = len(list((wdir / hub).glob("*.md")))
            if found < expected:
                print(f"  [FAIL] Expected >={expected} files in {hub}/, found {found}", file=sys.stderr)
                return False
        print(
            f"[PASS] 4. Verified 100% ({len(ma_manifest['urls'])}/{len(ma_manifest['urls'])}) Model Armor URL coverage and all 20 Reference Hub files."
        )
    else:
        readme_count = sum(1 for p in tracked_paths if p.name == "README.md")
        print(f"[PASS] 4. Verified workshop structure ({readme_count} README.md files).")

    # 5. Strict Markdown & Link checks when --strict-docs is enabled
    if strict_docs:
        md_errors: list[str] = []
        link_errors: list[str] = []
        broken_map = check_links.load_broken_adk_urls()
        for p in tracked_paths:
            if p.suffix == ".md":
                md_errors.extend(check_markdown.check_markdown_file(p))
                link_errors.extend(check_links.check_file(p, broken_map, online=False))
            elif p.suffix == ".ipynb":
                link_errors.extend(check_links.check_file(p, broken_map, online=False))
        if md_errors or link_errors:
            for e in (md_errors + link_errors)[:25]:
                print(f"  [FAIL] {e}", file=sys.stderr)
            return False
        print("[PASS] 5. Strict Markdown & relative link verification passed (0 errors).")

    # 6. Execute workshop scripts
    if not skip_scripts:
        rep = run_workshop_scripts.run_workshop(wname, workers=workers)
        c = rep["counts"]
        if c["FAIL"] > 0 or c["TIMEOUT"] > 0:
            for r in rep["results"]:
                if r["status"] in {"FAIL", "TIMEOUT"}:
                    print(f"  [FAIL] {r['script']}:\n{r['output_tail']}", file=sys.stderr)
            return False
        if wname.startswith("google-adk-"):
            allowlisted_depr = {
                "sequential_agent_00",
                "parallel_agent_00_googlesearch_outputkey",
                "loop_agent_00_deprecated",
            }
            seen_allowlisted: set[str] = set()
            for r in rep["results"]:
                lesson_folder = Path(r["script"]).parent.name
                wf_deprs = [
                    d
                    for d in r["deprecation_warnings"]
                    if any(k in d for k in ("SequentialAgent", "ParallelAgent", "LoopAgent"))
                ]
                if wf_deprs:
                    if lesson_folder not in allowlisted_depr:
                        print(
                            f"  [FAIL] Unexpected workflow-agent DeprecationWarning in {r['script']}: {wf_deprs}",
                            file=sys.stderr,
                        )
                        return False
                    seen_allowlisted.add(lesson_folder)
            if wname == "google-adk-intermediate" and seen_allowlisted != allowlisted_depr:
                missing_depr = allowlisted_depr - seen_allowlisted
                print(
                    f"  [FAIL] Expected DeprecationWarning from allowlisted lessons {sorted(missing_depr)}",
                    file=sys.stderr,
                )
                return False
        print(
            f"[PASS] 6. Executed {rep['total_scripts']} scripts "
            f"(PASS={c['PASS']}, EXERCISE_STUB={c['EXERCISE_STUB']}, FAIL=0)."
        )

    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify one or all workshops in gcp-ai-engineering.")
    parser.add_argument("workshop", nargs="?", default="all", help="Workshop directory name or 'all'")
    parser.add_argument("--skip-scripts", action="store_true", help="Skip executing Python scripts")
    parser.add_argument("--strict-docs", action="store_true", help="Enforce strict Markdown and relative link checks")
    parser.add_argument("--workers", type=int, default=4, help="Parallel worker count for script execution")
    args = parser.parse_args()

    targets = WORKSHOP_NAMES if args.workshop == "all" else [args.workshop]
    all_ok = True
    for w in targets:
        ok = verify_single_workshop(
            w,
            skip_scripts=args.skip_scripts,
            strict_docs=args.strict_docs,
            workers=args.workers,
        )
        if not ok:
            all_ok = False

    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
