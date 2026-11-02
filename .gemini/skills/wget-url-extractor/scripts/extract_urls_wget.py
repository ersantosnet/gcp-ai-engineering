#!/usr/bin/env python3
"""GNU Wget Recursive Spider & HTML Nav URL Extractor for NotebookLM Manifest Generation.

Uses GNU `wget` (`wget --spider --recursive --no-verbose --no-parent --no-directories --delete-after`
executed inside a temporary directory combined with `wget -qO-` HTML link harvesting on discovered
section hubs) to discover all documentation URLs under a seed URL, deduplicate and canonicalize them,
and write a structured JSON manifest grouped into semantic or consolidated NotebookLM partitions
(default <= 300 or up to 600 URLs per partition).
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
from pathlib import Path
import posixpath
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

FILE_PAGE_EXTENSIONS = (".html", ".htm", ".php", ".jsp", ".asp", ".aspx")
LANDING_PAGE_SLUGS = ("overview", "introduction", "index")

URL_REGEX = re.compile(r"https?://[^\s\"'<>]+")
HREF_REGEX = re.compile(r'href=["\']([^"\'#]+)["\']', re.IGNORECASE)


def normalize_seed_url(raw_url: str, is_flat_hub: bool = False) -> tuple[str, str, str]:
    """Validate and normalize the seed URL, returning (seed_url, domain, path_prefix).

    If the seed URL points to a document file (e.g., `/docs/latest/ml-guide.html`),
    a DevSite landing page (`/model-armor/overview`), or `is_flat_hub=True`
    (e.g., `/bigquery/docs/data-governance`), `seed_url` preserves the landing/hub
    URL while `path_prefix` resolves to its parent directory (`/docs/latest/`,
    `/model-armor/`, or `/bigquery/docs/`) so sibling guide and API pages are retained.
    """
    parsed = urlparse(raw_url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"Invalid URL '{raw_url}': must start with http:// or https:// and include a domain.")
    path = parsed.path or "/"
    last_segment = path.rsplit("/", 1)[-1]

    if (
        last_segment.lower().endswith(FILE_PAGE_EXTENSIONS)
        or last_segment.lower() in LANDING_PAGE_SLUGS
        or (is_flat_hub and not path.endswith("/") and path.count("/") >= 2)
    ):
        parent_dir = posixpath.dirname(path)
        path_prefix = parent_dir if parent_dir.endswith("/") else parent_dir + "/"
        normalized = urlunparse((parsed.scheme, parsed.netloc, path, "", "", ""))
        return normalized, parsed.netloc, path_prefix

    if not path.endswith("/") and "." not in last_segment:
        path = path + "/"
    normalized = urlunparse((parsed.scheme, parsed.netloc, path, "", "", ""))
    return normalized, parsed.netloc, path


class DevSiteHubHTMLParser(HTMLParser):
    """Stdlib HTML parser for DevSite (`docs.cloud.google.com`) book-nav sections and article body links."""

    def __init__(self, target_sections: list[str] | None = None) -> None:
        super().__init__()
        self.target_sections = {s.strip().lower() for s in (target_sections or []) if s.strip()}
        self.in_book_nav_depth = 0
        self.in_heading_li = False
        self.heading_text_parts: list[str] = []
        self.active_section_match = False
        self.in_article_body_depth = 0
        self.section_nav_hrefs: list[str] = []
        self.all_book_nav_hrefs: list[str] = []
        self.article_body_hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_dict = {k: (v or "") for k, v in attrs}
        cls = set(attr_dict.get("class", "").split())

        if tag == "nav" and "devsite-book-nav" in cls:
            self.in_book_nav_depth = 1
        elif self.in_book_nav_depth > 0 and tag == "nav":
            self.in_book_nav_depth += 1

        if self.in_book_nav_depth > 0 and tag == "li" and "devsite-nav-heading" in cls:
            self.in_heading_li = True
            self.heading_text_parts = []

        if self.in_article_body_depth > 0:
            if tag == "div":
                self.in_article_body_depth += 1
        elif tag == "div" and "devsite-article-body" in cls:
            self.in_article_body_depth = 1

        if tag == "a" and attr_dict.get("href"):
            href = attr_dict["href"]
            if self.in_book_nav_depth > 0 and not self.in_heading_li:
                self.all_book_nav_hrefs.append(href)
                if self.active_section_match:
                    self.section_nav_hrefs.append(href)
            if self.in_article_body_depth > 0:
                self.article_body_hrefs.append(href)

    def handle_data(self, data: str) -> None:
        if self.in_heading_li:
            self.heading_text_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if self.in_heading_li and tag == "li":
            self.in_heading_li = False
            heading = " ".join("".join(self.heading_text_parts).split()).lower()
            self.active_section_match = heading in self.target_sections
        if self.in_book_nav_depth > 0 and tag == "nav":
            self.in_book_nav_depth -= 1
            if self.in_book_nav_depth == 0:
                self.active_section_match = False
        if self.in_article_body_depth > 0 and tag == "div":
            self.in_article_body_depth -= 1


def extract_devsite_hub_urls(
    seed_url: str,
    domain: str,
    path_prefix: str,
    target_sections: list[str],
    include_body_links: bool = False,
    include_external_body_links: bool = False,
    include_all_nav: bool = False,
    nav_slug_pattern: re.Pattern[str] | None = None,
    keep_query: bool = False,
    include_pattern: re.Pattern[str] | None = None,
    exclude_pattern: re.Pattern[str] | None = None,
    seed_html_file: str = "",
    timeout: int = 20,
) -> tuple[list[str], str]:
    """Fetch a DevSite hub/tab page via `wget -qO-` (or read `seed_html_file`) and extract scoped section, full tab nav, & body URLs."""
    wget_cmd_parts = [
        "wget",
        "-qO-",
        "--user-agent=Mozilla/5.0 (compatible; GCP-AI-Engineering-WgetSpider/1.0)",
        seed_url,
    ]
    cmd_str = " ".join(shlex.quote(p) for p in wget_cmd_parts)
    if seed_html_file:
        html = Path(seed_html_file).read_text(encoding="utf-8", errors="ignore")
    else:
        html = subprocess.check_output(
            wget_cmd_parts,
            text=True,
            timeout=timeout,
            stderr=subprocess.DEVNULL,
        )

    parser = DevSiteHubHTMLParser(target_sections=target_sections)
    parser.feed(html)

    discovered: set[str] = set()
    seed_canon = canonicalize_url(
        seed_url,
        domain,
        "/",
        keep_query=keep_query,
        include_pattern=include_pattern,
        exclude_pattern=exclude_pattern,
    )
    if seed_canon:
        discovered.add(seed_canon)

    if include_all_nav:
        for raw_href in parser.all_book_nav_hrefs + parser.article_body_hrefs:
            resolved = urljoin(seed_url, raw_href)
            canon = canonicalize_url(
                resolved,
                domain,
                path_prefix,
                keep_query=keep_query,
                include_pattern=include_pattern,
                exclude_pattern=exclude_pattern,
            )
            if canon:
                discovered.add(canon)

    for raw_href in parser.section_nav_hrefs:
        resolved = urljoin(seed_url, raw_href)
        canon = canonicalize_url(
            resolved,
            domain,
            path_prefix,
            keep_query=keep_query,
            include_pattern=include_pattern,
            exclude_pattern=exclude_pattern,
        )
        if canon:
            discovered.add(canon)

    if nav_slug_pattern is not None:
        for raw_href in parser.all_book_nav_hrefs:
            resolved = urljoin(seed_url, raw_href)
            canon = canonicalize_url(
                resolved,
                domain,
                path_prefix,
                keep_query=keep_query,
                include_pattern=include_pattern,
                exclude_pattern=exclude_pattern,
            )
            if canon and nav_slug_pattern.search(canon):
                discovered.add(canon)

    if include_body_links:
        for raw_href in parser.article_body_hrefs:
            resolved = urljoin(seed_url, raw_href)
            # Allow cross-product bridge links on the same documentation domain (e.g. /knowledge-catalog/docs/*)
            canon = canonicalize_url(
                resolved,
                domain,
                "/",
                keep_query=keep_query,
                include_pattern=include_pattern,
                exclude_pattern=exclude_pattern,
            )
            if canon:
                discovered.add(canon)
            elif include_external_body_links:
                ext_canon = canonicalize_external_body_url(
                    resolved,
                    keep_query=keep_query,
                    include_pattern=include_pattern,
                    exclude_pattern=exclude_pattern,
                )
                if ext_canon:
                    discovered.add(ext_canon)

    return sorted(strip_devsite_redirect_aliases(discovered)), cmd_str


EXCLUDED_EXTERNAL_BODY_DOMAINS = (
    "console.cloud.google.com",
    "en.wikipedia.org",
    "wikipedia.org",
    "developers.google.com",
)

DEVSITE_REDIRECT_SUFFIXES = (
    ("/reference/rest/index", "/reference/rest"),
    ("/reference/rpc/index", "/reference/rpc"),
    ("/release-notes/releasenotes", "/release-notes"),
)


def strip_devsite_redirect_aliases(urls: set[str]) -> set[str]:
    """Normalize DevSite `/index` and `/releasenotes` alias URLs to their canonical parent slugs."""
    normalized: set[str] = set()
    for u in urls:
        replaced = u
        for alias_suffix, canonical_suffix in DEVSITE_REDIRECT_SUFFIXES:
            if u.endswith(alias_suffix):
                replaced = u[: -len(alias_suffix)] + canonical_suffix
                break
        normalized.add(replaced)
    return normalized


def canonicalize_external_body_url(
    candidate: str,
    keep_query: bool = False,
    include_pattern: re.Pattern[str] | None = None,
    exclude_pattern: re.Pattern[str] | None = None,
) -> str | None:
    """Clean and validate an external technical reference URL found inside a DevSite article body."""
    cleaned = candidate.strip().rstrip(".,;:)]>'\"")
    try:
        parsed = urlparse(cleaned)
    except ValueError:
        return None
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None
    netloc_lower = parsed.netloc.lower()
    if any(netloc_lower == d or netloc_lower.endswith("." + d) for d in EXCLUDED_EXTERNAL_BODY_DOMAINS):
        return None

    path = posixpath.normpath(parsed.path or "/")
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")
    lower_path = path.lower()
    if any(ch in lower_path for ch in ("{", "}", "$", "\\", " ")) or "/snippets/" in lower_path:
        return None
    for ext in REJECTED_EXTENSIONS:
        if lower_path.endswith(f".{ext}"):
            return None

    query = parsed.query if keep_query else ""
    canonical = urlunparse((parsed.scheme, netloc_lower, path, "", query, ""))
    if include_pattern is not None and not include_pattern.search(canonical):
        return None
    if exclude_pattern is not None and exclude_pattern.search(canonical):
        return None
    return canonical


def canonicalize_url(
    candidate: str,
    expected_domain: str,
    path_prefix: str,
    keep_query: bool = False,
    include_pattern: re.Pattern[str] | None = None,
    exclude_pattern: re.Pattern[str] | None = None,
) -> str | None:
    """Clean and filter a discovered URL to match the seed domain, path prefix, and optional regex filters."""
    cleaned = candidate.strip().rstrip(".,;:)]>'\"")
    try:
        parsed = urlparse(cleaned)
    except ValueError:
        return None

    if parsed.scheme not in ("http", "https"):
        return None
    if parsed.netloc.lower() != expected_domain.lower():
        return None

    path = posixpath.normpath(parsed.path or "/")
    if (parsed.path or "/").endswith("/") and not path.endswith("/"):
        path += "/"

    prefix_no_slash = path_prefix.rstrip("/")
    if not (path == prefix_no_slash or path.startswith(prefix_no_slash + "/")):
        return None

    # Normalize trailing slash for non-seed subpages so /foo and /foo/ deduplicate
    if path != path_prefix and path.endswith("/"):
        path = path.rstrip("/")

    # Exclude binary/static extensions, DevSite snippet metadata paths, or template placeholders
    lower_path = path.lower()
    if any(ch in lower_path for ch in ("{", "}", "$", "\\", " ")) or "/snippets/" in lower_path:
        return None
    for ext in REJECTED_EXTENSIONS:
        if lower_path.endswith(f".{ext}"):
            return None

    query = parsed.query if keep_query else ""
    canonical = urlunparse((parsed.scheme, parsed.netloc.lower(), path, "", query, ""))

    if include_pattern is not None and not include_pattern.search(canonical):
        return None
    if exclude_pattern is not None and exclude_pattern.search(canonical):
        return None

    return canonical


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
    include_pattern: re.Pattern[str] | None = None,
    exclude_pattern: re.Pattern[str] | None = None,
) -> tuple[set[str], set[str]]:
    """Use `wget -qO- <page_url>` to extract (filtered_links, unfiltered_in_scope_links) from HTML."""
    filtered: set[str] = set()
    raw_in_scope: set[str] = set()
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
        return filtered, raw_in_scope

    # 1. Extract all standard <a href="..."> links (both relative and absolute)
    for raw_href in HREF_REGEX.findall(html):
        resolved = urljoin(page_url, raw_href)
        unfiltered_canon = canonicalize_url(resolved, domain, path_prefix, keep_query=keep_query)
        if unfiltered_canon:
            raw_in_scope.add(unfiltered_canon)
        canon = canonicalize_url(
            resolved,
            domain,
            path_prefix,
            keep_query=keep_query,
            include_pattern=include_pattern,
            exclude_pattern=exclude_pattern,
        )
        if canon:
            filtered.add(canon)

    # 2. Extract any direct sub-path strings embedded in DevSite/navigation components
    escaped_prefix = re.escape(path_prefix.rstrip("/"))
    rel_pattern = re.compile(rf"(?:https?://{re.escape(domain)})?({escaped_prefix}/[a-zA-Z0-9_\-/.]+)")
    for rel_match in rel_pattern.findall(html):
        resolved = f"https://{domain}{rel_match}"
        unfiltered_canon = canonicalize_url(resolved, domain, path_prefix, keep_query=keep_query)
        if unfiltered_canon:
            raw_in_scope.add(unfiltered_canon)
        canon = canonicalize_url(
            resolved,
            domain,
            path_prefix,
            keep_query=keep_query,
            include_pattern=include_pattern,
            exclude_pattern=exclude_pattern,
        )
        if canon:
            filtered.add(canon)

    return filtered, raw_in_scope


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
    include_pattern: re.Pattern[str] | None = None,
    exclude_pattern: re.Pattern[str] | None = None,
) -> tuple[list[str], str, float, bool]:
    """Execute GNU `wget --spider --recursive --no-directories` inside a temp dir plus `wget -qO-` hub harvesting."""
    reject_csv = ",".join(REJECTED_EXTENSIONS)
    include_dir = path_prefix.rstrip("/") or "/"

    discovered: set[str] = set()
    seed_canonical = canonicalize_url(
        seed_url,
        domain,
        path_prefix,
        keep_query=keep_query,
        include_pattern=include_pattern,
        exclude_pattern=exclude_pattern,
    )
    if seed_canonical:
        discovered.add(seed_canonical)

    start_time = time.monotonic()
    timed_out_or_capped = False

    # Step 1: Harvest links from seed URL and representative documentation hubs via `wget -qO-`
    initial_filtered, initial_raw = harvest_html_links_via_wget(
        seed_url,
        domain,
        path_prefix,
        keep_query=keep_query,
        include_pattern=include_pattern,
        exclude_pattern=exclude_pattern,
    )
    discovered.update(initial_filtered)

    # Select diverse depth-1 hub pages to capture full navigation trees and Python ML API hubs
    hub_candidates: list[str] = []
    for u in sorted(initial_raw):
        if any(tok in u for tok in ("/ml-", "/mllib-", "pyspark.ml", "pyspark.mllib")):
            if u not in hub_candidates:
                hub_candidates.append(u)

    priority_keywords = ("introduction", "overview", "reference", "standard-sql", "rest", "ml", "ai", "quickstart", "api/python")
    for kw in priority_keywords:
        for u in sorted(initial_raw):
            if kw in u and u not in hub_candidates:
                hub_candidates.append(u)
                break
    for u in sorted(initial_raw):
        if len(hub_candidates) >= 40:
            break
        if u not in hub_candidates:
            hub_candidates.append(u)

    secondary_api_hubs: set[str] = set()
    for hub_url in hub_candidates:
        if max_urls > 0 and len(discovered) >= max_urls:
            timed_out_or_capped = True
            break
        hub_filtered, hub_raw = harvest_html_links_via_wget(
            hub_url,
            domain,
            path_prefix,
            keep_query=keep_query,
            include_pattern=include_pattern,
            exclude_pattern=exclude_pattern,
        )
        discovered.update(hub_filtered)
        for cand in hub_raw:
            if ("pyspark.ml" in cand or "pyspark.mllib" in cand) and cand.endswith(("pyspark.ml.html", "pyspark.mllib.html")):
                secondary_api_hubs.add(cand)

    for api_hub in sorted(secondary_api_hubs):
        if api_hub not in hub_candidates:
            api_filtered, _ = harvest_html_links_via_wget(
                api_hub,
                domain,
                path_prefix,
                keep_query=keep_query,
                include_pattern=include_pattern,
                exclude_pattern=exclude_pattern,
            )
            discovered.update(api_filtered)

    # Step 2: Run `wget --spider --recursive --no-directories --delete-after` inside a TemporaryDirectory
    with tempfile.TemporaryDirectory(prefix="wget_spider_work_") as tmp_work_dir:
        log_path = Path(tmp_work_dir) / "wget_spider.log"
        cmd: list[str] = [
            "wget",
            "--spider",
            "--recursive",
            "--no-directories",
            "--delete-after",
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

        proc = subprocess.Popen(
            cmd,
            cwd=tmp_work_dir,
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
                        canon = canonicalize_url(
                            match,
                            domain,
                            path_prefix,
                            keep_query=keep_query,
                            include_pattern=include_pattern,
                            exclude_pattern=exclude_pattern,
                        )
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
                    canon = canonicalize_url(
                        match,
                        domain,
                        path_prefix,
                        keep_query=keep_query,
                        include_pattern=include_pattern,
                        exclude_pattern=exclude_pattern,
                    )
                    if canon:
                        discovered.add(canon)
        finally:
            if proc.poll() is None:
                proc.kill()

    elapsed_total = round(time.monotonic() - start_time, 2)
    sorted_urls = sorted(discovered)
    if max_urls > 0 and len(sorted_urls) > max_urls:
        sorted_urls = sorted_urls[:max_urls]
        timed_out_or_capped = True

    return sorted_urls, cmd_str, elapsed_total, timed_out_or_capped


def classify_url_category(url: str, portal_prefix: str = "") -> tuple[int, str, str]:
    """Return (sort_order, category_key, category_label) for semantic NotebookLM grouping."""
    path = urlparse(url).path.lower()
    portal_lower = portal_prefix.lower()

    # Special handling for Managed Spark / Dataproc portals: separate Guides & MCP (P1) from REST/RPC Reference (P2)
    if portal_lower.startswith(("/managed-spark/", "/dataproc/")) or path.startswith(("/managed-spark/", "/dataproc/")):
        if "/reference/rest" in path or "/reference/rpc" in path:
            return (2, "rest_and_rpc_reference", "REST API v1 & RPC Reference")
        return (1, "guides_lightning_serverless_and_mcp", "Guides, Lightning Engine, Serverless, Clusters & MCP Reference")

    # 1. AI, ML (BQML / Spark ML), Vector Search, BigFrames & Notebooks
    ai_ml_tokens = (
        "bigquery-ml", "bqml", "machine-learning", "create-machine-learning",
        "ai-", "gemini", "llm", "embedding", "vector", "rag", "dataframes",
        "bigframes", "notebook", "colab", "spark", "remote-function",
        "inference", "forecast", "anomaly", "contribution-analysis",
        "model-", "models", "evaluate", "predict", "transform", "hyperparameter",
        "ml-", "mllib-", "pyspark.ml",
    )
    if any(tok in path for tok in ai_ml_tokens):
        return (1, "ai_ml_and_dataframes", "AI, ML, Vector Search & DataFrames")

    # 2. SQL Reference, GQL & Query Syntax
    if "/reference/standard-sql/" in path or "/reference/gql" in path or "query-" in path or "sql" in path or "gql" in path or "udf" in path or "routines" in path:
        return (2, "sql_and_query_reference", "Standard SQL, GQL & Query Syntax")

    # 3. REST/RPC API Reference, CLI (`bq`), Audit Logs & Error/System Tables
    if "/reference/" in path or "/api/" in path or "bq-command-line" in path or "audit" in path or "information-schema" in path or "release-notes" in path or "quotas" in path or "error-messages" in path:
        return (3, "api_cli_and_system_reference", "API Reference, CLI & System Reference")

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
    custom_notebook_title: str = "",
) -> dict:
    """Create the structured JSON manifest with semantic or consolidated NotebookLM partitions."""
    partitions = []
    slug = "-".join([p for p in re.split(r"[^a-zA-Z0-9]+", path_prefix) if p]) or "root"

    if semantic_partitions and urls:
        buckets: dict[tuple[int, str, str], list[str]] = {}
        for u in urls:
            key = classify_url_category(u, portal_prefix=path_prefix)
            buckets.setdefault(key, []).append(u)

        part_idx = 1
        for (_, cat_key, cat_label), cat_urls in sorted(buckets.items(), key=lambda x: x[0][0]):
            cat_urls_sorted = sorted(cat_urls)
            sub_parts = max(1, (len(cat_urls_sorted) + partition_size - 1) // partition_size)
            for i in range(0, len(cat_urls_sorted), partition_size):
                sub_num = (i // partition_size) + 1
                chunk = cat_urls_sorted[i : i + partition_size]
                suffix = f" (Part {sub_num}/{sub_parts})" if sub_parts > 1 else ""
                if "bigquery" in path_prefix.lower():
                    default_title = f"BigQuery Docs — P{part_idx}: {cat_label}{suffix}"
                elif path_prefix.lower().startswith("/managed-spark/"):
                    default_title = f"Google Cloud Managed Service for Apache Spark — P{part_idx}: {cat_label}{suffix}"
                else:
                    default_title = f"{domain} ({slug}) — P{part_idx}: {cat_label}{suffix}"
                partitions.append(
                    {
                        "partition_index": part_idx,
                        "partition_id": f"P{part_idx}",
                        "category_key": cat_key,
                        "category_label": cat_label,
                        "suggested_notebook_title": (
                            f"{custom_notebook_title} — P{part_idx}: {cat_label}{suffix}"
                            if custom_notebook_title
                            else default_title
                        ),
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
            suffix = f" (Part {part_num}/{total_parts})" if total_parts > 1 else ""
            partitions.append(
                {
                    "partition_index": part_num,
                    "category_key": "consolidated" if total_parts == 1 else "sequential",
                    "category_label": "Consolidated Single Partition" if total_parts == 1 else f"Sequential Partition {part_num}",
                    "suggested_notebook_title": (
                        f"{custom_notebook_title}{suffix}"
                        if custom_notebook_title
                        else f"{domain} — {slug} (Part {part_num}/{total_parts})"
                    ),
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
    parser.add_argument("--url", required=True, help="Seed URL to spider (e.g., https://spark.apache.org/docs/latest/ml-guide.html)")
    parser.add_argument("--output", default="", help="Output JSON file path (default: docs/url-manifests/<domain>-<slug>-urls.json)")
    parser.add_argument("--max-depth", type=int, default=3, help="Maximum recursion depth for wget --level (0 for unlimited, default: 3)")
    parser.add_argument("--max-urls", type=int, default=2500, help="Maximum unique URLs to collect before stopping (0 for unlimited, default: 2500)")
    parser.add_argument("--wait", type=float, default=0.1, help="Wait seconds between requests (default: 0.1)")
    parser.add_argument("--timeout", type=int, default=25, help="Maximum wall-clock seconds for wget --spider verification after HTML nav harvest (default: 25)")
    parser.add_argument("--keep-query", action="store_true", help="Preserve URL query strings (?foo=bar) instead of stripping them")
    parser.add_argument("--ignore-robots", action="store_true", help="Set --execute=robots=off if robots.txt blocks wget --spider on a public docs site")
    parser.add_argument("--partition-size", type=int, default=500, help="Max URLs per NotebookLM partition (default: 500, supports up to 600)")
    parser.add_argument("--no-semantic-partitions", action="store_true", help="Chunk sequentially/consolidated instead of grouping into semantic NotebookLM categories")
    parser.add_argument("--include-regex", default="", help="Optional regular expression that discovered URLs must match")
    parser.add_argument("--exclude-regex", default="", help="Optional regular expression to exclude matching URLs")
    parser.add_argument("--notebook-title", default="", help="Optional custom title prefix for the NotebookLM partition(s)")
    parser.add_argument(
        "--devsite-nav-section",
        action="append",
        default=[],
        help="Extract links under specific DevSite book-nav heading(s) (e.g., --devsite-nav-section Govern) for flat Cloud Docs topic hubs",
    )
    parser.add_argument(
        "--include-body-links",
        action="store_true",
        help="When extracting from a DevSite topic hub, also include same-domain documentation links inside div.devsite-article-body",
    )
    parser.add_argument(
        "--nav-slug-regex",
        default="",
        help="Optional regex to select additional sibling links from the DevSite book-nav (e.g. discovery/labels/privacy guides)",
    )
    parser.add_argument(
        "--hub-only",
        action="store_true",
        help="Skip full parent-directory recursive wget --spider when extracting a scoped DevSite topic hub",
    )
    parser.add_argument(
        "--seed-html-file",
        default="",
        help="Optional local HTML snapshot path for offline testing or pre-fetched DevSite hub parsing",
    )
    parser.add_argument(
        "--merge-manifest",
        default="",
        help="Optional path to an existing JSON URL manifest from which to merge additional matching URLs (e.g., SQL/REST API references)",
    )
    parser.add_argument(
        "--merge-manifest-regex",
        default="",
        help="Regex filter applied to URLs loaded from --merge-manifest",
    )
    parser.add_argument(
        "--extra-tab-url",
        action="append",
        default=[],
        help="Repeatable additional DevSite tab URL (or URL::LOCAL_HTML_FILE) to harvest full devsite-book-nav and body links across multi-tab portals",
    )
    parser.add_argument(
        "--include-external-body-links",
        action="store_true",
        help="When --include-body-links is set, also retain external technical reference URLs (e.g., Gluten, Velox, Terraform, Cloud Blog) while excluding console UI links",
    )
    parser.add_argument(
        "--path-prefix",
        default="",
        help="Optional explicit path prefix override (e.g., /managed-spark/) when a product portal spans sibling directories like /managed-spark/docs and /managed-spark/pricing",
    )

    args = parser.parse_args()
    is_flat_hub = bool(args.devsite_nav_section or args.include_body_links or args.hub_only)
    seed_url, domain, path_prefix = normalize_seed_url(args.url, is_flat_hub=is_flat_hub)
    if args.path_prefix:
        path_prefix = args.path_prefix if args.path_prefix.startswith("/") else "/" + args.path_prefix
        if not path_prefix.endswith("/"):
            path_prefix += "/"
    output_path = Path(args.output) if args.output else default_output_path(domain, path_prefix)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    include_pattern = re.compile(args.include_regex) if args.include_regex else None
    exclude_pattern = re.compile(args.exclude_regex) if args.exclude_regex else None
    nav_slug_pattern = re.compile(args.nav_slug_regex) if args.nav_slug_regex else None

    print(f"[*] Starting GNU wget extraction on: {seed_url}")
    print(f"    Domain: {domain} | Path Prefix: {path_prefix} | Max Depth: {args.max_depth} | Max URLs: {args.max_urls} | Timeout: {args.timeout}s")

    start_wall = time.monotonic()
    discovered_set: set[str] = set()
    wget_cmd = ""
    capped = False

    if args.devsite_nav_section or args.include_body_links:
        hub_urls, hub_cmd = extract_devsite_hub_urls(
            seed_url=seed_url,
            domain=domain,
            path_prefix=path_prefix,
            target_sections=args.devsite_nav_section,
            include_body_links=args.include_body_links,
            include_external_body_links=args.include_external_body_links,
            include_all_nav=False,
            nav_slug_pattern=nav_slug_pattern,
            keep_query=args.keep_query,
            include_pattern=include_pattern,
            exclude_pattern=exclude_pattern,
            seed_html_file=args.seed_html_file,
            timeout=max(15, args.timeout),
        )
        discovered_set.update(hub_urls)
        wget_cmd = hub_cmd

    for tab_spec in args.extra_tab_url:
        if "::" in tab_spec:
            tab_url, tab_html = tab_spec.split("::", 1)
        else:
            tab_url, tab_html = tab_spec, ""
        # Harvest full tab book-nav + in-prefix body links (only apply cross-domain/external body harvesting on explicit topic guides)
        tab_urls, tab_cmd = extract_devsite_hub_urls(
            seed_url=tab_url.strip(),
            domain=domain,
            path_prefix=path_prefix,
            target_sections=args.devsite_nav_section,
            include_body_links=False,
            include_external_body_links=False,
            include_all_nav=not bool(args.devsite_nav_section),
            nav_slug_pattern=nav_slug_pattern,
            keep_query=args.keep_query,
            include_pattern=include_pattern,
            exclude_pattern=exclude_pattern,
            seed_html_file=tab_html.strip(),
            timeout=max(15, args.timeout),
        )
        discovered_set.update(tab_urls)
        if not wget_cmd:
            wget_cmd = tab_cmd

    if not args.hub_only:
        spider_urls, spider_cmd, _, capped = run_wget_spider(
            seed_url=seed_url,
            domain=domain,
            path_prefix=path_prefix,
            max_depth=args.max_depth,
            max_urls=args.max_urls,
            wait_seconds=args.wait,
            timeout_seconds=args.timeout,
            keep_query=args.keep_query,
            respect_robots=not args.ignore_robots,
            include_pattern=include_pattern,
            exclude_pattern=exclude_pattern,
        )
        discovered_set.update(spider_urls)
        wget_cmd = spider_cmd

    if args.merge_manifest:
        merge_data = json.loads(Path(args.merge_manifest).read_text(encoding="utf-8"))
        merge_re = re.compile(args.merge_manifest_regex) if args.merge_manifest_regex else None
        for cand in merge_data.get("urls", []):
            canon = canonicalize_url(
                cand,
                domain,
                path_prefix,
                keep_query=args.keep_query,
                include_pattern=include_pattern,
                exclude_pattern=exclude_pattern,
            )
            if canon is None and args.include_external_body_links:
                canon = canonicalize_external_body_url(
                    cand,
                    keep_query=args.keep_query,
                    include_pattern=include_pattern,
                    exclude_pattern=exclude_pattern,
                )
            if canon and (merge_re is None or merge_re.search(canon)):
                discovered_set.add(canon)

    urls = sorted(strip_devsite_redirect_aliases(discovered_set))
    if args.max_urls > 0 and len(urls) > args.max_urls:
        urls = urls[: args.max_urls]
        capped = True
    elapsed = round(time.monotonic() - start_wall, 2)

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
        custom_notebook_title=args.notebook_title,
    )
    if args.devsite_nav_section:
        manifest["devsite_nav_sections"] = args.devsite_nav_section

    output_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"[+] Extracted {manifest['total_unique_urls']} unique URLs in {elapsed}s across {manifest['notebooklm_partitions_count']} NotebookLM partition(s):")
    for p in manifest["notebooklm_partitions_summary"]:
        print(f"    - P{p['partition_index']}: {p['suggested_notebook_title']} ({p['url_count']} URLs)")
    print(f"[+] Saved JSON manifest to: {output_path.resolve()}")


if __name__ == "__main__":
    main()
