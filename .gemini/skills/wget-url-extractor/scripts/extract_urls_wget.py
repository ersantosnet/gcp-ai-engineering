#!/usr/bin/env python3
"""GNU Wget Recursive Spider URL Extractor for NotebookLM Manifest Generation.

Uses `wget --spider --recursive --no-verbose --no-parent` (per the GNU Wget
Recursive Spidering methodology) to discover all documentation URLs under a
seed URL, deduplicate and canonicalize them, and write a structured JSON
manifest pre-partitioned into 300-URL NotebookLM chunks.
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
from urllib.parse import urlparse, urlunparse


REJECTED_EXTENSIONS = (
    "zip", "tar", "gz", "tgz", "bz2", "xz", "7z",
    "pdf", "png", "jpg", "jpeg", "gif", "svg", "webp", "ico",
    "css", "js", "map", "woff", "woff2", "ttf", "eot",
    "mp4", "webm", "mp3", "wav", "ogg", "xml", "json", "rss",
)

URL_REGEX = re.compile(r"https?://[^\s\"'<>]+")


def normalize_seed_url(raw_url: str) -> tuple[str, str, str]:
    """Validate and normalize the seed URL, returning (seed_url, domain, path_prefix)."""
    parsed = urlparse(raw_url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"Invalid URL '{raw_url}': must start with http:// or https:// and include a domain.")
    path = parsed.path or "/"
    # Normalize directory-like paths without file extensions to end with '/'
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
    cleaned = candidate.rstrip(".,;:)]>'\"")
    try:
        parsed = urlparse(cleaned)
    except ValueError:
        return None

    if parsed.scheme not in ("http", "https"):
        return None
    if parsed.netloc.lower() != expected_domain.lower():
        return None

    path = parsed.path or "/"
    # Strip trailing slash only if non-root so /bigquery/docs/foo and /bigquery/docs/foo/ deduplicate
    prefix_no_slash = path_prefix.rstrip("/")
    if not (path == prefix_no_slash or path.startswith(prefix_no_slash + "/")):
        return None

    # Exclude binary/static extensions
    lower_path = path.lower()
    for ext in REJECTED_EXTENSIONS:
        if lower_path.endswith(f".{ext}"):
            return None

    query = parsed.query if keep_query else ""
    # Always strip URL #fragments so anchor links on the same page deduplicate
    return urlunparse((parsed.scheme, parsed.netloc.lower(), path, "", query, ""))


def default_output_path(domain: str, path_prefix: str) -> Path:
    """Build a descriptive default output JSON filename under docs/url-manifests/."""
    slug_parts = [p for p in re.split(r"[^a-zA-Z0-9]+", f"{domain}-{path_prefix}") if p]
    slug = "-".join(slug_parts).lower()[:80]
    return Path("docs/url-manifests") / f"{slug}-urls.json"


def run_wget_spider(
    seed_url: str,
    domain: str,
    path_prefix: str,
    max_depth: int = 3,
    max_urls: int = 1500,
    wait_seconds: float = 0.2,
    timeout_seconds: int = 180,
    keep_query: bool = False,
    respect_robots: bool = True,
) -> tuple[list[str], str, float, bool]:
    """Execute `wget --spider --recursive` and collect canonical sub-page URLs."""
    reject_csv = ",".join(REJECTED_EXTENSIONS)

    with tempfile.NamedTemporaryFile(mode="w+", prefix="wget_spider_", suffix=".log", delete=False) as tmp_log:
        log_path = Path(tmp_log.name)

    cmd: list[str] = [
        "wget",
        "--spider",
        "--recursive",
        "--no-verbose",
        "--no-parent",
        f"--domains={domain}",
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

        # Final read of the log file after wget exits
        if log_path.exists():
            content = log_path.read_text(encoding="utf-8", errors="ignore")
            for match in URL_REGEX.findall(content):
                canon = canonicalize_url(match, domain, path_prefix, keep_query=keep_query)
                if canon:
                    discovered.add(canon)
                    if max_urls > 0 and len(discovered) >= max_urls:
                        timed_out_or_capped = True
                        break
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


def build_manifest(
    seed_url: str,
    domain: str,
    path_prefix: str,
    urls: list[str],
    wget_command: str,
    elapsed_seconds: float,
    timed_out_or_capped: bool,
    partition_size: int = 300,
) -> dict:
    """Create the structured JSON manifest with 300-URL NotebookLM partitions."""
    partitions = []
    total_parts = max(1, (len(urls) + partition_size - 1) // partition_size) if urls else 0
    slug = "-".join([p for p in re.split(r"[^a-zA-Z0-9]+", path_prefix) if p]) or "root"

    for idx in range(0, len(urls), partition_size):
        part_num = (idx // partition_size) + 1
        chunk = urls[idx : idx + partition_size]
        partitions.append(
            {
                "partition_index": part_num,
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
    parser.add_argument("--max-urls", type=int, default=1500, help="Maximum unique URLs to collect before stopping (0 for unlimited, default: 1500)")
    parser.add_argument("--wait", type=float, default=0.2, help="Wait seconds between requests (default: 0.2)")
    parser.add_argument("--timeout", type=int, default=180, help="Maximum wall-clock seconds for wget before graceful stop (default: 180)")
    parser.add_argument("--keep-query", action="store_true", help="Preserve URL query strings (?foo=bar) instead of stripping them")
    parser.add_argument("--ignore-robots", action="store_true", help="Set --execute=robots=off if robots.txt blocks wget --spider on a public docs site")
    parser.add_argument("--partition-size", type=int, default=300, help="Max URLs per NotebookLM partition (default: 300)")

    args = parser.parse_args()
    seed_url, domain, path_prefix = normalize_seed_url(args.url)
    output_path = Path(args.output) if args.output else default_output_path(domain, path_prefix)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"[*] Starting GNU wget --spider crawl on: {seed_url}")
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
    )

    output_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"[+] Extracted {manifest['total_unique_urls']} unique URLs in {elapsed}s ({manifest['notebooklm_partitions_count']} NotebookLM partition(s)).")
    print(f"[+] Saved JSON manifest to: {output_path.resolve()}")


if __name__ == "__main__":
    main()
