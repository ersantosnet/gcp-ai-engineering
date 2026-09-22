#!/usr/bin/env python3
"""GNU Wget Recursive Spider & HTML Nav URL Extractor for NotebookLM Manifest Generation.

Uses GNU `wget` (`wget --spider --recursive --no-verbose --no-parent` combined
with `wget -qO-` HTML link harvesting on discovered section hubs) to discover
all documentation URLs under a seed URL, deduplicate and canonicalize them, and
write a structured JSON manifest grouped into semantic NotebookLM partitions
(<= 300 URLs per partition).
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
import time
from urllib.parse import urljoin, urlparse, urlunparse


REJECTED_EXTENSIONS = (
    "zip", "tar", "gz", "tgz", "bz2", "xz", "7z",
    "pdf", "png", "jpg", "jpeg", "gif", "svg", "webp", "ico",
    "css", "js", "map", "woff", "woff2", "ttf", "eot",
    "mp4", "webm", "mp3", "wav", "ogg", "xml", "json", "rss",
)

URL_REGEX = re.compile(r"https?://[^\s\"'<>]+")
HREF_REGEX = re.compile(r'href=["\']([^"\'#]+)["\']', re.IGNORECASE)


def normalize_seed_url(raw_url: str) -> tuple[str, str, str]:
    """Validate and normalize the seed URL, returning (seed_url, domain, path_prefix)."""
    parsed = urlparse(raw_url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"Invalid URL '{raw_url}': must start with http:// or https:// and include a domain.")
    path = parsed.path or "/"
    last_segment = path.rsplit("/", 1)[-1]
    if not path.endswith("/") and "." not in last_segment:
        path = path + "/"
    normalized = urlunparse((parsed.scheme, parsed.netloc, path, "", "", ""))
    return normalized, parsed.netloc, path


def canonicalize_url(
    candidate: str,
    expected_domain: str,
    path_prefix: str,
    keep_query: bool = False,
) -> str | None:
    """Clean and filter a discovered URL to match the seed domain and path prefix."""
    cleaned = candidate.strip().rstrip(".,;:)]>'\"")
    try:
        parsed = urlparse(cleaned)
    except ValueError:
        return None

    if parsed.scheme not in ("http", "https"):
        return None
    if parsed.netloc.lower() != expected_domain.lower():
        return None

    path = parsed.path or "/"
    prefix_no_slash = path_prefix.rstrip("/")
    if not (path == prefix_no_slash or path.startswith(prefix_no_slash + "/")):
        return None

    # Normalize trailing slash for non-seed subpages so /foo and /foo/ deduplicate
    if path != path_prefix and path.endswith("/"):
        path = path.rstrip("/")

    # Exclude binary/static extensions or template placeholders
    lower_path = path.lower()
    if any(ch in lower_path for ch in ("{", "}", "$", "\\", " ")):
        return None
    for ext in REJECTED_EXTENSIONS:
        if lower_path.endswith(f".{ext}"):
            return None

    query = parsed.query if keep_query else ""
    return urlunparse((parsed.scheme, parsed.netloc.lower(), path, "", query, ""))


def default_output_path(domain: str, path_prefix: str) -> Path:
    """Build a descriptive default output JSON filename under docs/url-manifests/."""
    slug_parts = [p for p in re.split(r"[^a-zA-Z0-9]+", f"{domain}-{path_prefix}") if p]
    slug = "-".join(slug_parts).lower()[:80]
    return Path("docs/url-manifests") / f"{slug}-urls.json"


def harvest_html_links_via_wget(
    page_url: str,
    domain: str,
    path_prefix: str,
    keep_query: bool = False,
    timeout: int = 12,
) -> set[str]:
    """Use `wget -qO- <page_url>` to extract all in-scope <a href> and path links from HTML."""
    found: set[str] = set()
    try:
        html = subprocess.check_output(
            [
                "wget",
                "-qO-",
                "--user-agent=Mozilla/5.0 (compatible; GCP-AI-Engineering-WgetSpider/1.0)",
                page_url,
            ],
            text=True,
            timeout=timeout,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        return found

    # 1. Extract all standard <a href="..."> links (both relative and absolute)
    for raw_href in HREF_REGEX.findall(html):
        resolved = urljoin(page_url, raw_href)
        canon = canonicalize_url(resolved, domain, path_prefix, keep_query=keep_query)
        if canon:
            found.add(canon)

    # 2. Extract any direct sub-path strings embedded in DevSite/navigation components
    escaped_prefix = re.escape(path_prefix.rstrip("/"))
    rel_pattern = re.compile(rf"(?:https?://{re.escape(domain)})?({escaped_prefix}/[a-zA-Z0-9_\-/]+)")
    for rel_match in rel_pattern.findall(html):
        resolved = f"https://{domain}{rel_match}"
        canon = canonicalize_url(resolved, domain, path_prefix, keep_query=keep_query)
        if canon:
            found.add(canon)

    return found


def run_wget_spider(
    seed_url: str,
    domain: str,
    path_prefix: str,
    max_depth: int = 3,
    max_urls: int = 2500,
    wait_seconds: float = 0.2,
    timeout_seconds: int = 30,
    keep_query: bool = False,
    respect_robots: bool = True,
) -> tuple[list[str], str, float, bool]:
    """Execute GNU `wget --spider --recursive` plus `wget -qO-` hub link harvesting."""
    reject_csv = ",".join(REJECTED_EXTENSIONS)
    include_dir = path_prefix.rstrip("/") or "/"

    with tempfile.NamedTemporaryFile(mode="w+", prefix="wget_spider_", suffix=".log", delete=False) as tmp_log:
        log_path = Path(tmp_log.name)

    cmd: list[str] = [
        "wget",
        "--spider",
        "--recursive",
        "--no-verbose",
        "--no-parent",
        f"--domains={domain}",
        f"--include-directories={include_dir}",
        f"--reject={reject_csv}",
        f"--execute=robots={'on' if respect_robots else 'off'}",
        "--user-agent=Mozilla/5.0 (compatible; GCP-AI-Engineering-WgetSpider/1.0)",
        f"--output-file={log_path}",
    ]
    if max_depth > 0:
        cmd.append(f"--level={max_depth}")
    if wait_seconds > 0:
        cmd.extend([f"--wait={wait_seconds}", "--random-wait"])
    cmd.append(seed_url)

    cmd_str = " ".join(shlex.quote(part) for part in cmd)
    discovered: set[str] = set()
    seed_canonical = canonicalize_url(seed_url, domain, path_prefix, keep_query=keep_query)
    if seed_canonical:
        discovered.add(seed_canonical)

    start_time = time.monotonic()
    timed_out_or_capped = False

    # Step 1: Harvest links from seed URL and representative documentation hubs via `wget -qO-`
    initial_links = harvest_html_links_via_wget(seed_url, domain, path_prefix, keep_query=keep_query)
    discovered.update(initial_links)

    # Select diverse depth-1 hub pages to capture full DevSite book navigation trees
    hub_candidates: list[str] = []
    priority_keywords = ("introduction", "overview", "reference", "standard-sql", "rest", "ml", "ai", "quickstart")
    for kw in priority_keywords:
        for u in sorted(initial_links):
            if kw in u and u not in hub_candidates:
                hub_candidates.append(u)
                break
    for u in sorted(initial_links):
        if len(hub_candidates) >= 6:
            break
        if u not in hub_candidates:
            hub_candidates.append(u)

    for hub_url in hub_candidates:
        if max_urls > 0 and len(discovered) >= max_urls:
            timed_out_or_capped = True
            break
        hub_links = harvest_html_links_via_wget(hub_url, domain, path_prefix, keep_query=keep_query)
        discovered.update(hub_links)

    # Step 2: Run `wget --spider --recursive` to verify reachability and discover deeper links
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        shell=False,
    )

    try:
        last_pos = 0
        while proc.poll() is None:
            elapsed = time.monotonic() - start_time
            if log_path.exists():
                with log_path.open("r", encoding="utf-8", errors="ignore") as lf:
                    lf.seek(last_pos)
                    chunk = lf.read()
                    last_pos = lf.tell()
                for match in URL_REGEX.findall(chunk):
                    canon = canonicalize_url(match, domain, path_prefix, keep_query=keep_query)
                    if canon:
                        discovered.add(canon)

            if (max_urls > 0 and len(discovered) >= max_urls) or (timeout_seconds > 0 and elapsed >= timeout_seconds):
                timed_out_or_capped = True
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                break
            time.sleep(0.25)

        if log_path.exists():
            content = log_path.read_text(encoding="utf-8", errors="ignore")
            for match in URL_REGEX.findall(content):
                canon = canonicalize_url(match, domain, path_prefix, keep_query=keep_query)
                if canon:
                    discovered.add(canon)
    finally:
        if log_path.exists():
            try:
                log_path.unlink()
            except OSError:
                pass

    elapsed_total = round(time.monotonic() - start_time, 2)
    sorted_urls = sorted(discovered)
    if max_urls > 0 and len(sorted_urls) > max_urls:
        sorted_urls = sorted_urls[:max_urls]
        timed_out_or_capped = True

    return sorted_urls, cmd_str, elapsed_total, timed_out_or_capped


def classify_url_category(url: str) -> tuple[int, str, str]:
    """Return (sort_order, category_key, category_label) for semantic NotebookLM grouping."""
    path = urlparse(url).path.lower()

    # 1. AI, ML (BQML), Vector Search, BigFrames & Notebooks
    ai_ml_tokens = (
        "bigquery-ml", "bqml", "machine-learning", "create-machine-learning",
        "ai-", "gemini", "llm", "embedding", "vector", "rag", "dataframes",
        "bigframes", "notebook", "colab", "spark", "remote-function",
        "inference", "forecast", "anomaly", "contribution-analysis",
        "model-", "models", "evaluate", "predict", "transform", "hyperparameter",
    )
    if any(tok in path for tok in ai_ml_tokens):
        return (1, "ai_ml_and_dataframes", "AI, BQML, Vector Search & BigFrames")

    # 2. SQL Reference, GQL & Query Syntax
    if "/reference/standard-sql/" in path or "/reference/gql" in path or "query-" in path or "sql" in path or "gql" in path or "udf" in path or "routines" in path:
        return (2, "sql_and_query_reference", "Standard SQL, GQL & Query Syntax")

    # 3. REST/RPC API Reference, CLI (`bq`), Audit Logs & Error/System Tables
    if "/reference/" in path or "bq-command-line" in path or "audit" in path or "information-schema" in path or "release-notes" in path or "quotas" in path or "error-messages" in path:
        return (3, "api_cli_and_system_reference", "REST/RPC APIs, bq CLI, INFORMATION_SCHEMA & Reference")

    # 4. Core Architecture, Ingestion, Storage, Security & Governance User Guides
    return (4, "core_guides_and_operations", "Core User Guides: Ingestion, Storage, Governance & Performance")


def build_manifest(
    seed_url: str,
    domain: str,
    path_prefix: str,
    urls: list[str],
    wget_command: str,
    elapsed_seconds: float,
    timed_out_or_capped: bool,
    partition_size: int = 300,
    semantic_partitions: bool = True,
) -> dict:
    """Create the structured JSON manifest with semantic <=300-URL NotebookLM partitions."""
    partitions = []
    slug = "-".join([p for p in re.split(r"[^a-zA-Z0-9]+", path_prefix) if p]) or "root"

    if semantic_partitions and urls:
        buckets: dict[tuple[int, str, str], list[str]] = {}
        for u in urls:
            key = classify_url_category(u)
            buckets.setdefault(key, []).append(u)

        part_idx = 1
        for (_, cat_key, cat_label), cat_urls in sorted(buckets.items(), key=lambda x: x[0][0]):
            cat_urls_sorted = sorted(cat_urls)
            sub_parts = max(1, (len(cat_urls_sorted) + partition_size - 1) // partition_size)
            for i in range(0, len(cat_urls_sorted), partition_size):
                sub_num = (i // partition_size) + 1
                chunk = cat_urls_sorted[i : i + partition_size]
                suffix = f" (Part {sub_num}/{sub_parts})" if sub_parts > 1 else ""
                partitions.append(
                    {
                        "partition_index": part_idx,
                        "category_key": cat_key,
                        "category_label": cat_label,
                        "suggested_notebook_title": f"BigQuery Docs — P{part_idx}: {cat_label}{suffix}"
                        if "bigquery" in path_prefix.lower()
                        else f"{domain} ({slug}) — P{part_idx}: {cat_label}{suffix}",
                        "url_count": len(chunk),
                        "urls": chunk,
                    }
                )
                part_idx += 1
    else:
        total_parts = max(1, (len(urls) + partition_size - 1) // partition_size) if urls else 0
        for idx in range(0, len(urls), partition_size):
            part_num = (idx // partition_size) + 1
            chunk = urls[idx : idx + partition_size]
            partitions.append(
                {
                    "partition_index": part_num,
                    "category_key": "sequential",
                    "category_label": f"Sequential Partition {part_num}",
                    "suggested_notebook_title": f"{domain} — {slug} (Part {part_num}/{total_parts})",
                    "url_count": len(chunk),
                    "urls": chunk,
                }
            )

    return {
        "seed_url": seed_url,
        "domain": domain,
        "path_prefix": path_prefix,
        "method": "wget_spider",
        "wget_command": wget_command,
        "extracted_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "elapsed_seconds": elapsed_seconds,
        "timed_out_or_capped": timed_out_or_capped,
        "total_unique_urls": len(urls),
        "notebooklm_partition_size": partition_size,
        "notebooklm_partitions_count": len(partitions),
        "notebooklm_partitions_summary": [
            {
                "partition_index": p["partition_index"],
                "suggested_notebook_title": p["suggested_notebook_title"],
                "url_count": p["url_count"],
            }
            for p in partitions
        ],
        "urls": urls,
        "notebooklm_partitions": partitions,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Extract sub-page URLs from a documentation base URL using GNU wget --spider and write a JSON manifest for NotebookLM."
    )
    parser.add_argument("--url", required=True, help="Seed URL to spider (e.g., https://docs.cloud.google.com/bigquery/docs/)")
    parser.add_argument("--output", default="", help="Output JSON file path (default: docs/url-manifests/<domain>-<slug>-urls.json)")
    parser.add_argument("--max-depth", type=int, default=3, help="Maximum recursion depth for wget --level (0 for unlimited, default: 3)")
    parser.add_argument("--max-urls", type=int, default=2500, help="Maximum unique URLs to collect before stopping (0 for unlimited, default: 2500)")
    parser.add_argument("--wait", type=float, default=0.1, help="Wait seconds between requests (default: 0.1)")
    parser.add_argument("--timeout", type=int, default=25, help="Maximum wall-clock seconds for wget --spider verification after HTML nav harvest (default: 25)")
    parser.add_argument("--keep-query", action="store_true", help="Preserve URL query strings (?foo=bar) instead of stripping them")
    parser.add_argument("--ignore-robots", action="store_true", help="Set --execute=robots=off if robots.txt blocks wget --spider on a public docs site")
    parser.add_argument("--partition-size", type=int, default=300, help="Max URLs per NotebookLM partition (default: 300)")
    parser.add_argument("--no-semantic-partitions", action="store_true", help="Chunk sequentially instead of grouping into semantic NotebookLM categories")

    args = parser.parse_args()
    seed_url, domain, path_prefix = normalize_seed_url(args.url)
    output_path = Path(args.output) if args.output else default_output_path(domain, path_prefix)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"[*] Starting GNU wget extraction on: {seed_url}")
    print(f"    Domain: {domain} | Path Prefix: {path_prefix} | Max Depth: {args.max_depth} | Max URLs: {args.max_urls} | Timeout: {args.timeout}s")

    urls, wget_cmd, elapsed, capped = run_wget_spider(
        seed_url=seed_url,
        domain=domain,
        path_prefix=path_prefix,
        max_depth=args.max_depth,
        max_urls=args.max_urls,
        wait_seconds=args.wait,
        timeout_seconds=args.timeout,
        keep_query=args.keep_query,
        respect_robots=not args.ignore_robots,
    )

    manifest = build_manifest(
        seed_url=seed_url,
        domain=domain,
        path_prefix=path_prefix,
        urls=urls,
        wget_command=wget_cmd,
        elapsed_seconds=elapsed,
        timed_out_or_capped=capped,
        partition_size=args.partition_size,
        semantic_partitions=not args.no_semantic_partitions,
    )

    output_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"[+] Extracted {manifest['total_unique_urls']} unique URLs in {elapsed}s across {manifest['notebooklm_partitions_count']} semantic NotebookLM partition(s):")
    for p in manifest["notebooklm_partitions_summary"]:
        print(f"    - P{p['partition_index']}: {p['suggested_notebook_title']} ({p['url_count']} URLs)")
    print(f"[+] Saved JSON manifest to: {output_path.resolve()}")


if __name__ == "__main__":
    main()
