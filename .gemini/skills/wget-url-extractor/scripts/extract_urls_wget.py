#!/usr/bin/env python3
"""GNU Wget Recursive Spider & HTML Nav URL Extractor for NotebookLM Manifest Generation.

Uses GNU `wget` (`wget --spider --recursive --no-verbose --no-parent --no-directories --delete-after`
executed inside a temporary directory combined with `wget -qO-` HTML link harvesting on discovered
section hubs) to discover all documentation URLs under a seed URL, deduplicate and canonicalize them,
filter out `404` broken links, and write a structured JSON manifest grouped into semantic or
consolidated NotebookLM partitions (default <= 300 or up to 600 URLs per partition).
"""

from __future__ import annotations

import argparse
import atexit
import json
import posixpath
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse, urlunparse

sys.dont_write_bytecode = True
_PYCACHE_DIR = Path(__file__).resolve().parent / "__pycache__"
shutil.rmtree(_PYCACHE_DIR, ignore_errors=True)
atexit.register(shutil.rmtree, _PYCACHE_DIR, True)

WGET_BIN = shutil.which("wget") or "/usr/bin/wget"

REJECTED_EXTENSIONS = (
    "zip", "tar", "gz", "tgz", "bz2", "xz", "7z",
    "pdf", "png", "jpg", "jpeg", "gif", "svg", "webp", "ico",
    "css", "js", "map", "woff", "woff2", "ttf", "eot",
    "mp4", "webm", "mp3", "wav", "ogg", "xml", "json", "rss", "inv",
    "avro", "parquet", "orc", "ipc", "yaml", "yml", "ipynb",
    "db", "git", "crt", "pem", "key", "pyx", "py", "txt",
)

SITEMAP_LOC_REGEX = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>", re.IGNORECASE)

INVALID_URL_PATH_CHARS = (
    "{", "}", "$", "\\", " ", "(", ")", "=", ",", ";", "'", '"', "`", "<", ">", "|", "^",
)

SPHINX_NOISE_SUFFIXES = (
    "/genindex.html",
    "/py-modindex.html",
    "/np-modindex.html",
    "/search.html",
    "/genindex",
    "/py-modindex",
    "/np-modindex",
)


def _is_doc_noise_path(lower_path: str) -> bool:
    """Return True if `lower_path` is a framework build/CDN/Sphinx index artifact rather than a doc page."""
    return (
        "/snippets/" in lower_path
        or "/_sources/" in lower_path
        or "/.netlify/" in lower_path
        or lower_path.endswith(SPHINX_NOISE_SUFFIXES)
        or ("/api/" in lower_path and lower_path.endswith("/search"))
    )

FILE_PAGE_EXTENSIONS = (".html", ".htm", ".php", ".jsp", ".asp", ".aspx")
LANDING_PAGE_SLUGS = ("overview", "introduction", "index")

URL_REGEX = re.compile(r"https?://[^\s\"'<>]+")
HREF_REGEX = re.compile(r'href=["\']([^"\'#]+)["\']', re.IGNORECASE)
BROKEN_SUMMARY_HEADER_RE = re.compile(r"^Found\s+\d+\s+broken\s+links?\.", re.IGNORECASE)
PRE_GA_API_SEGMENT_RE = re.compile(
    r"/(?:v\d+(?:p\d+)?(?:alpha|beta)\w*|alpha|beta)(?:/|$)",
    re.IGNORECASE,
)


def is_pre_ga_api_reference_url(url_or_path: str) -> bool:
    """Return True if `url_or_path` is a pre-GA (`/reference/` alpha/beta) API endpoint.

    Preserves stable GA versions (`v1`, `v2`, `v3`) as well as Dataflow's canonical
    production REST surface (`/reference/rest/v1b3/*`) and non-reference user guides.
    """
    raw = url_or_path.strip()
    path = urlparse(raw).path if "://" in raw else raw
    lower_path = path.lower()
    if "/reference/" not in lower_path:
        return False
    return bool(PRE_GA_API_SEGMENT_RE.search(lower_path))


def normalize_exclude_dirs(raw_dirs: list[str] | None) -> list[str]:
    """Parse repeatable/comma-separated `--exclude-directories` flags into normalized URL path prefixes."""
    result: list[str] = []
    for entry in raw_dirs or []:
        for part in entry.split(","):
            cleaned = part.strip()
            if not cleaned:
                continue
            if not cleaned.startswith("/"):
                cleaned = "/" + cleaned
            if cleaned != "/" and cleaned.endswith("/"):
                cleaned = cleaned.rstrip("/")
            if cleaned not in result:
                result.append(cleaned)
    return result


def is_excluded_dir(path: str, exclude_dirs: list[str] | None) -> bool:
    """Return True if `path` falls inside any directory prefix in `exclude_dirs`."""
    if not exclude_dirs:
        return False
    norm = path.rstrip("/") or "/"
    for excl in exclude_dirs:
        if excl == "/":
            return True
        if norm == excl or norm.startswith(excl + "/"):
            return True
    return False


def parse_wget_broken_urls(log_text: str) -> set[str]:
    """Extract raw `404` / non-existent URLs reported by GNU `wget --spider` in `wget_spider.log`."""
    broken: set[str] = set()
    lines = log_text.splitlines()
    in_broken_summary = False

    for idx, line in enumerate(lines):
        stripped = line.strip()
        if BROKEN_SUMMARY_HEADER_RE.match(stripped):
            in_broken_summary = True
            continue
        if in_broken_summary:
            if stripped.startswith("FINISHED "):
                in_broken_summary = False
                continue
            for match in URL_REGEX.findall(stripped):
                broken.add(match.rstrip(":.,;)>'\""))

        if (
            "Remote file does not exist" in stripped
            or "broken link!!!" in stripped
            or "ERROR 404" in stripped
            or "ERROR 410" in stripped
            or "404 Not Found" in stripped
        ):
            for match in URL_REGEX.findall(stripped):
                broken.add(match.rstrip(":.,;)>'\""))
            for back in range(idx - 1, max(-1, idx - 4), -1):
                prev = lines[back].strip()
                if not prev:
                    continue
                if "200 OK" in prev:
                    break
                prev_urls = URL_REGEX.findall(prev)
                if prev_urls:
                    for match in prev_urls:
                        broken.add(match.rstrip(":.,;)>'\""))
                    break
    return broken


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
    exclude_dirs: list[str] | None = None,
    seed_html_file: str = "",
    timeout: int = 20,
) -> tuple[list[str], str]:
    """Fetch a DevSite hub/tab page via `wget -qO-` (or read `seed_html_file`) and extract scoped section, full tab nav, & body URLs."""
    wget_cmd_parts = [
        WGET_BIN,
        "-qO-",
        "--user-agent=Mozilla/5.0 (compatible; GCP-AI-Engineering-WgetSpider/1.0)",
        seed_url,
    ]
    cmd_str = " ".join(shlex.quote(p) for p in wget_cmd_parts)
    if seed_html_file:
        html = Path(seed_html_file).read_text(encoding="utf-8", errors="ignore")
    else:
        html = subprocess.check_output(  # noqa: S603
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
        exclude_dirs=exclude_dirs,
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
                exclude_dirs=exclude_dirs,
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
            exclude_dirs=exclude_dirs,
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
                exclude_dirs=exclude_dirs,
            )
            if canon and nav_slug_pattern.search(canon):
                discovered.add(canon)

    if include_body_links:
        for raw_href in parser.article_body_hrefs:
            resolved = urljoin(seed_url, raw_href)
            canon = canonicalize_url(
                resolved,
                domain,
                "/",
                keep_query=keep_query,
                include_pattern=include_pattern,
                exclude_pattern=exclude_pattern,
                exclude_dirs=exclude_dirs,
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
    """Normalize DevSite redirect aliases and deduplicate `<dir>/index.html`, `<dir>`, and `<page>` aliases."""
    normalized: set[str] = set()
    for u in urls:
        replaced = u
        for alias_suffix, canonical_suffix in DEVSITE_REDIRECT_SUFFIXES:
            if u.endswith(alias_suffix):
                replaced = u[: -len(alias_suffix)] + canonical_suffix
                break
        normalized.add(replaced)

    deduped: set[str] = set()
    for u in normalized:
        parsed_u = urlparse(u)
        is_github_blob = parsed_u.netloc.lower() == "github.com" and "/blob/" in parsed_u.path
        # 1. Drop `<dir>/index.html` when `<dir>/` is already present (e.g. `/docs/latest/index.html` vs `/docs/latest/`)
        if not is_github_blob and u.endswith("/index.html") and u[: -len("index.html")] in normalized:
            continue
        # 1b. Drop MkDocs/Material `llmstxt` `<dir>/index.md` raw mirror when `<dir>/` or `<dir>` is already present
        if not is_github_blob and u.endswith("/index.md"):
            base_slash = u[: -len("index.md")]
            if base_slash in normalized or base_slash.rstrip("/") in normalized:
                continue
        # 2. Drop slashless `<dir>` when `<dir>/` or `<dir>/index.html` is already present
        if not u.endswith("/") and ((u + "/") in normalized or (u + "/index.html") in normalized):
            continue
        # 3. Drop extensionless `<page>` when `<page>.html` is already present (e.g. `ml-guide` vs `ml-guide.html`)
        last_seg = parsed_u.path.rsplit("/", 1)[-1]
        if not u.endswith("/") and "." not in last_seg and (u + ".html") in normalized:
            continue
        deduped.add(u)
    return deduped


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
    if any(ch in lower_path for ch in INVALID_URL_PATH_CHARS) or _is_doc_noise_path(lower_path):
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
    exclude_dirs: list[str] | None = None,
    preserve_dir_slash: bool = False,
) -> str | None:
    """Clean and filter a discovered URL to match the seed domain, path prefix, and optional filters."""
    cleaned = candidate.strip().rstrip(".,;:)]>'\"")
    try:
        parsed = urlparse(cleaned)
    except ValueError:
        return None

    if parsed.scheme not in ("http", "https"):
        return None
    domain_lower = parsed.netloc.lower()
    if domain_lower != expected_domain.lower():
        return None

    raw_path = parsed.path or "/"
    if "//" in raw_path or "/.../" in raw_path or raw_path.startswith("/..."):
        return None
    path = posixpath.normpath(raw_path)
    if raw_path.endswith("/") and not path.endswith("/"):
        path += "/"

    prefix_no_slash = path_prefix.rstrip("/")
    if not (path == prefix_no_slash or path.startswith(prefix_no_slash + "/")):
        return None

    if is_excluded_dir(path, exclude_dirs):
        return None

    keep_trailing = preserve_dir_slash or (
        domain_lower == "spark.apache.org" and path.startswith("/docs/latest/api/sql/")
    )
    if path != "/" and path != path_prefix and path.endswith("/") and not keep_trailing:
        path = path.rstrip("/")
    path = path or "/"

    lower_path = path.lower()
    if any(ch in lower_path for ch in INVALID_URL_PATH_CHARS) or _is_doc_noise_path(lower_path):
        return None
    for ext in REJECTED_EXTENSIONS:
        if lower_path.endswith(f".{ext}"):
            return None

    query = parsed.query if keep_query else ""
    canonical = urlunparse((parsed.scheme, domain_lower, path, "", query, ""))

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
    exclude_dirs: list[str] | None = None,
    preserve_dir_slash: bool = False,
) -> tuple[set[str], set[str]]:
    """Use `wget -qO- <page_url>` to extract (filtered_links, unfiltered_in_scope_links) from HTML."""
    filtered: set[str] = set()
    raw_in_scope: set[str] = set()
    try:
        html = subprocess.check_output(  # noqa: S603
            [
                WGET_BIN,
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
        unfiltered_canon = canonicalize_url(
            resolved,
            domain,
            path_prefix,
            keep_query=keep_query,
            exclude_dirs=exclude_dirs,
            preserve_dir_slash=preserve_dir_slash,
        )
        if unfiltered_canon:
            raw_in_scope.add(unfiltered_canon)
        canon = canonicalize_url(
            resolved,
            domain,
            path_prefix,
            keep_query=keep_query,
            include_pattern=include_pattern,
            exclude_pattern=exclude_pattern,
            exclude_dirs=exclude_dirs,
            preserve_dir_slash=preserve_dir_slash,
        )
        if canon:
            filtered.add(canon)

    # 2. Extract any direct sub-path strings embedded in DevSite/navigation components.
    #    Only run when path_prefix is a non-root directory (e.g. /bigquery/docs/ or /docs/latest/);
    #    on root "/" portals, "/..." matches HTML closing tags (</div>) and external https:// literals.
    prefix_clean = path_prefix.rstrip("/")
    if prefix_clean:
        escaped_prefix = re.escape(prefix_clean)
        rel_pattern = re.compile(
            rf"(?<![/:a-zA-Z0-9_])(?:https?://{re.escape(domain)})?({escaped_prefix}/[a-zA-Z0-9_\-/.]+)"
        )
        for rel_match in rel_pattern.findall(html):
            resolved = f"https://{domain}{rel_match}"
            unfiltered_canon = canonicalize_url(
                resolved,
                domain,
                path_prefix,
                keep_query=keep_query,
                exclude_dirs=exclude_dirs,
                preserve_dir_slash=preserve_dir_slash,
            )
            if unfiltered_canon:
                raw_in_scope.add(unfiltered_canon)
            canon = canonicalize_url(
                resolved,
                domain,
                path_prefix,
                keep_query=keep_query,
                include_pattern=include_pattern,
                exclude_pattern=exclude_pattern,
                exclude_dirs=exclude_dirs,
                preserve_dir_slash=preserve_dir_slash,
            )
            if canon:
                filtered.add(canon)

    return filtered, raw_in_scope


def build_sitemap_candidates(domain: str, path_prefix: str) -> list[str]:
    """Return ordered sitemap URL candidates covering sub-path MkDocs/mike and root Astro/Starlight sitemaps."""
    candidates: list[str] = []
    norm_prefix = path_prefix if path_prefix.startswith("/") else "/" + path_prefix
    if not norm_prefix.endswith("/"):
        norm_prefix += "/"

    def _add(url: str) -> None:
        if url not in candidates:
            candidates.append(url)

    if norm_prefix != "/":
        _add(f"https://{domain}{norm_prefix}sitemap.xml")
        _add(f"https://{domain}{norm_prefix}sitemap-index.xml")
        segments = [seg for seg in norm_prefix.strip("/").split("/") if seg]
        if len(segments) > 1:
            _add(f"https://{domain}/{segments[0]}/sitemap.xml")
            _add(f"https://{domain}/{segments[0]}/sitemap-index.xml")

    _add(f"https://{domain}/sitemap.xml")
    _add(f"https://{domain}/sitemap-index.xml")
    _add(f"https://{domain}/sitemap_index.xml")
    return candidates


def harvest_sitemap_urls(
    domain: str,
    path_prefix: str,
    keep_query: bool = False,
    include_pattern: re.Pattern[str] | None = None,
    exclude_pattern: re.Pattern[str] | None = None,
    exclude_dirs: list[str] | None = None,
    preserve_dir_slash: bool = False,
    sitemap_file: str = "",
    timeout: int = 15,
) -> set[str]:
    """Fetch `sitemap.xml` / `sitemap-index.xml` via `wget -qO-` (or read `sitemap_file`) and canonicalize `<loc>` URLs."""
    discovered: set[str] = set()
    xml_text = ""
    if sitemap_file:
        try:
            xml_text = Path(sitemap_file).read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return discovered
    else:
        for sm_url in build_sitemap_candidates(domain, path_prefix):
            try:
                candidate_xml = subprocess.check_output(  # noqa: S603
                    [
                        WGET_BIN,
                        "-qO-",
                        "--user-agent=Mozilla/5.0 (compatible; GCP-AI-Engineering-WgetSpider/1.0)",
                        sm_url,
                    ],
                    text=True,
                    timeout=timeout,
                    stderr=subprocess.DEVNULL,
                )
            except (OSError, subprocess.SubprocessError):
                continue
            if candidate_xml and SITEMAP_LOC_REGEX.search(candidate_xml):
                xml_text = candidate_xml
                break

    if not xml_text:
        return discovered

    locs = SITEMAP_LOC_REGEX.findall(xml_text)
    child_sitemaps: list[str] = []
    for loc in locs:
        if loc.lower().endswith(".xml"):
            child_sitemaps.append(loc)
            continue
        canon = canonicalize_url(
            loc,
            domain,
            path_prefix,
            keep_query=keep_query,
            include_pattern=include_pattern,
            exclude_pattern=exclude_pattern,
            exclude_dirs=exclude_dirs,
            preserve_dir_slash=preserve_dir_slash,
        )
        if canon:
            discovered.add(canon)

    for child_url in child_sitemaps[:10]:
        child_xml = ""
        if sitemap_file:
            local_child: Path | None = None
            if child_url.startswith("file://"):
                local_child = Path(urlparse(child_url).path)
            elif not child_url.startswith(("http://", "https://")):
                local_child = Path(sitemap_file).parent / child_url
            if local_child is not None and local_child.exists():
                try:
                    child_xml = local_child.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    child_xml = ""
        else:
            try:
                child_xml = subprocess.check_output(  # noqa: S603
                    [
                        WGET_BIN,
                        "-qO-",
                        "--user-agent=Mozilla/5.0 (compatible; GCP-AI-Engineering-WgetSpider/1.0)",
                        child_url,
                    ],
                    text=True,
                    timeout=timeout,
                    stderr=subprocess.DEVNULL,
                )
            except (OSError, subprocess.SubprocessError):
                child_xml = ""

        for loc in SITEMAP_LOC_REGEX.findall(child_xml):
            canon = canonicalize_url(
                loc,
                domain,
                path_prefix,
                keep_query=keep_query,
                include_pattern=include_pattern,
                exclude_pattern=exclude_pattern,
                exclude_dirs=exclude_dirs,
                preserve_dir_slash=preserve_dir_slash,
            )
            if canon:
                discovered.add(canon)

    return discovered


def _check_single_url_http(url: str, timeout: int = 12) -> tuple[str, int]:
    """Check whether `url` returns a live HTTP 2xx/3xx status via HEAD with GET fallback."""
    headers = {"User-Agent": "Mozilla/5.0 (compatible; GCP-AI-Engineering-WgetSpider/1.0)"}
    for method in ("HEAD", "GET"):
        req = urllib.request.Request(url, method=method, headers=headers)  # noqa: S310
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
                return url, int(resp.status)
        except urllib.error.HTTPError as exc:
            if method == "HEAD" and exc.code in (403, 405, 501):
                continue
            return url, int(exc.code)
        except Exception:
            if method == "HEAD":
                continue
            return url, -1
    return url, -1


def verify_urls_http(
    urls: list[str],
    timeout: int = 12,
    max_workers: int = 16,
) -> tuple[list[str], list[dict[str, object]]]:
    """Verify candidate URLs concurrently via HTTP HEAD/GET, retaining only live 2xx/3xx pages."""
    if not urls:
        return [], []
    valid: list[str] = []
    dropped: list[dict[str, object]] = []
    with ThreadPoolExecutor(max_workers=max(1, min(max_workers, len(urls)))) as pool:
        results = list(pool.map(lambda u: _check_single_url_http(u, timeout=timeout), urls))
    for u, code in results:
        if 200 <= code < 400:
            valid.append(u)
        else:
            dropped.append({"url": u, "http_status": code})
    return sorted(valid), dropped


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
    exclude_dirs: list[str] | None = None,
    preserve_dir_slash: bool = False,
    extra_seed_urls: list[str] | None = None,
    out_broken_urls: set[str] | None = None,
) -> tuple[list[str], str, float, bool]:
    """Execute GNU `wget --spider --recursive --no-directories` inside a temp dir plus `wget -qO-` hub harvesting."""
    reject_csv = ",".join(REJECTED_EXTENSIONS)
    include_dir = path_prefix.rstrip("/") or "/"
    norm_exclude_dirs = normalize_exclude_dirs(exclude_dirs)

    discovered: set[str] = set()
    all_seeds = [seed_url, *(u.strip() for u in (extra_seed_urls or []) if u.strip())]
    for s_url in all_seeds:
        seed_canonical = canonicalize_url(
            s_url,
            domain,
            path_prefix,
            keep_query=keep_query,
            include_pattern=include_pattern,
            exclude_pattern=exclude_pattern,
            exclude_dirs=norm_exclude_dirs,
            preserve_dir_slash=preserve_dir_slash,
        )
        if seed_canonical:
            discovered.add(seed_canonical)

    start_time = time.monotonic()
    timed_out_or_capped = False

    # Step 1: Harvest links from seed URL(s) and representative documentation hubs via `wget -qO-`
    initial_raw: set[str] = set()
    for s_url in all_seeds:
        s_filtered, s_raw = harvest_html_links_via_wget(
            s_url,
            domain,
            path_prefix,
            keep_query=keep_query,
            include_pattern=include_pattern,
            exclude_pattern=exclude_pattern,
            exclude_dirs=norm_exclude_dirs,
            preserve_dir_slash=preserve_dir_slash,
        )
        discovered.update(s_filtered)
        initial_raw.update(s_raw)

    # Select diverse depth-1 hub pages to capture full navigation trees and Python/SQL API hubs
    hub_candidates: list[str] = []
    for u in sorted(initial_raw):
        if any(tok in u for tok in ("/ml-", "/mllib-", "pyspark.ml", "pyspark.mllib", "/api/python/", "/api/sql")):
            if u not in hub_candidates:
                hub_candidates.append(u)

    priority_keywords = (
        "introduction", "overview", "reference", "standard-sql", "sql-ref",
        "sql-programming-guide", "sql-data-sources", "structured-streaming",
        "spark-connect", "rest", "ml", "ai", "quickstart", "api/python",
    )
    for kw in priority_keywords:
        for u in sorted(initial_raw):
            if kw in u and u not in hub_candidates:
                hub_candidates.append(u)
                break
    for u in sorted(initial_raw):
        if len(hub_candidates) >= 50:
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
            exclude_dirs=norm_exclude_dirs,
            preserve_dir_slash=preserve_dir_slash,
        )
        discovered.update(hub_filtered)
        for cand in hub_raw:
            if (
                (("pyspark.ml" in cand or "pyspark.mllib" in cand) and cand.endswith(("pyspark.ml.html", "pyspark.mllib.html")))
                or ("/api/python/" in cand and cand.endswith("/index.html"))
            ):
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
                exclude_dirs=norm_exclude_dirs,
                preserve_dir_slash=preserve_dir_slash,
            )
            discovered.update(api_filtered)

    # Step 2: Run `wget --spider --recursive --no-directories --delete-after` inside a TemporaryDirectory
    broken_canon_set: set[str] = set()
    with tempfile.TemporaryDirectory(prefix="wget_spider_work_") as tmp_work_dir:
        log_path = Path(tmp_work_dir) / "wget_spider.log"
        cmd: list[str] = [
            WGET_BIN,
            "--spider",
            "--recursive",
            "--no-directories",
            "--delete-after",
            "--no-verbose",
            "--no-parent",
            f"--domains={domain}",
            f"--include-directories={include_dir}",
        ]
        if norm_exclude_dirs:
            cmd.append(f"--exclude-directories={','.join(norm_exclude_dirs)}")
        cmd.extend(
            [
                f"--reject={reject_csv}",
                f"--execute=robots={'on' if respect_robots else 'off'}",
                "--user-agent=Mozilla/5.0 (compatible; GCP-AI-Engineering-WgetSpider/1.0)",
                f"--output-file={log_path}",
            ]
        )
        if max_depth > 0:
            cmd.append(f"--level={max_depth}")
        if wait_seconds > 0:
            cmd.extend([f"--wait={wait_seconds}", "--random-wait"])
        cmd.extend(all_seeds)

        cmd_str = " ".join(shlex.quote(part) for part in cmd)

        proc = subprocess.Popen(  # noqa: S603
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
                            exclude_dirs=norm_exclude_dirs,
                            preserve_dir_slash=preserve_dir_slash,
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
                raw_broken = parse_wget_broken_urls(content)
                for b_url in raw_broken:
                    b_canon = canonicalize_url(
                        b_url,
                        domain,
                        path_prefix,
                        keep_query=keep_query,
                        preserve_dir_slash=preserve_dir_slash,
                    )
                    if b_canon:
                        broken_canon_set.add(b_canon)
                    broken_canon_set.add(b_url)
                for match in URL_REGEX.findall(content):
                    if match.rstrip(":.,;)>'\"") in raw_broken:
                        continue
                    canon = canonicalize_url(
                        match,
                        domain,
                        path_prefix,
                        keep_query=keep_query,
                        include_pattern=include_pattern,
                        exclude_pattern=exclude_pattern,
                        exclude_dirs=norm_exclude_dirs,
                        preserve_dir_slash=preserve_dir_slash,
                    )
                    if canon and canon not in broken_canon_set:
                        discovered.add(canon)
        finally:
            if proc.poll() is None:
                proc.kill()

    if broken_canon_set:
        discovered.difference_update(broken_canon_set)
        if out_broken_urls is not None:
            out_broken_urls.update(broken_canon_set)

    elapsed_total = round(time.monotonic() - start_time, 2)
    sorted_urls = sorted(strip_devsite_redirect_aliases(discovered))
    if max_urls > 0 and len(sorted_urls) > max_urls:
        sorted_urls = sorted_urls[:max_urls]
        timed_out_or_capped = True

    return sorted_urls, cmd_str, elapsed_total, timed_out_or_capped


GITHUB_EXCLUDED_TOP_DIRS = {
    "tests",
    "test",
    ".github",
    ".git",
    "assets",
    "scripts",
    "node_modules",
    "__pycache__",
}

GITHUB_SAMPLE_ENTRYPOINT_NAMES = {
    "agent.py",
    "main.py",
    "app.py",
    "server.py",
    "workflow.py",
    "root_agent.py",
}

ADK_P4_SDK_SUBPACKAGES = {
    "tools",
    "integrations",
    "cli",
    "evaluation",
    "telemetry",
    "optimization",
}


def parse_github_repo_spec(spec: str) -> tuple[str, str, str]:
    """Parse `OWNER/REPO` or `https://github.com/OWNER/REPO[/tree/REF]` into `(owner, repo, ref_or_empty)`."""
    raw = spec.strip().rstrip("/")
    if raw.startswith(("http://", "https://")):
        parsed = urlparse(raw)
        parts = [p for p in parsed.path.strip("/").split("/") if p]
    else:
        parts = [p for p in raw.strip("/").split("/") if p]
    if len(parts) < 2:
        raise ValueError(f"Invalid GitHub repository spec: {spec!r} (expected OWNER/REPO or https://github.com/OWNER/REPO)")
    owner, repo = parts[0], parts[1]
    if repo.endswith(".git"):
        repo = repo[:-4]
    ref = ""
    if len(parts) >= 4 and parts[2] in ("tree", "blob"):
        ref = parts[3]
    return owner, repo, ref


def harvest_github_repo_urls(
    repo_spec: str,
    tree_file: str = "",
    timeout: int = 25,
) -> tuple[list[str], dict[str, object]]:
    """Query GitHub Git Trees API (or offline `tree_file` fixture) and curate NotebookLM-ready `blob/<ref>/<path>` URLs."""
    owner, repo, explicit_ref = parse_github_repo_spec(repo_spec)
    full_name = f"{owner}/{repo}"
    canonical_repo_url = f"https://github.com/{full_name}"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "Mozilla/5.0 (compatible; GCP-AI-Engineering-WgetSpider/1.0)",
    }

    if tree_file:
        tree_payload = json.loads(Path(tree_file).read_text(encoding="utf-8"))
        branch = explicit_ref or str(tree_payload.get("default_branch") or "main")
    else:
        branch = explicit_ref
        if not branch:
            repo_req = urllib.request.Request(  # noqa: S310
                f"https://api.github.com/repos/{full_name}",
                headers=headers,
            )
            with urllib.request.urlopen(repo_req, timeout=timeout) as resp:  # noqa: S310
                repo_meta = json.loads(resp.read().decode("utf-8"))
            branch = str(repo_meta.get("default_branch") or "main")

        tree_req = urllib.request.Request(  # noqa: S310
            f"https://api.github.com/repos/{full_name}/git/trees/{branch}?recursive=1",
            headers=headers,
        )
        with urllib.request.urlopen(tree_req, timeout=timeout) as resp:  # noqa: S310
            tree_payload = json.loads(resp.read().decode("utf-8"))

    blobs = [item for item in tree_payload.get("tree", []) if item.get("type") == "blob"]
    has_src_dir = any(str(b.get("path", "")).startswith("src/") for b in blobs)

    curated: set[str] = {canonical_repo_url}
    for b in blobs:
        rel_path = str(b.get("path") or "").strip("/")
        if not rel_path:
            continue
        parts = rel_path.split("/")
        top_dir = parts[0] if len(parts) > 1 else "(root)"
        if top_dir in GITHUB_EXCLUDED_TOP_DIRS or "/tests/" in f"/{rel_path}/" or "/__pycache__/" in f"/{rel_path}/":
            continue
        filename = parts[-1]
        if filename in ("llms-full.txt", "llms.txt"):
            continue
        suffix = Path(filename).suffix.lower()

        is_sample_tree = rel_path.startswith(("contributing/samples/", "samples/"))
        keep = False
        if suffix in (".md", ".rst", ".ipynb"):
            keep = True
        elif suffix == ".py":
            if filename.startswith("test_") or filename.endswith("_test.py"):
                keep = False
            elif is_sample_tree:
                keep = filename in GITHUB_SAMPLE_ENTRYPOINT_NAMES
            elif rel_path.startswith("src/"):
                keep = True
            elif not has_src_dir:
                keep = True

        if keep:
            curated.add(f"https://github.com/{full_name}/blob/{branch}/{rel_path}")

    sorted_urls = sorted(curated)
    summary: dict[str, object] = {
        "full_name": full_name,
        "canonical_repo_url": canonical_repo_url,
        "branch": branch,
        "raw_blob_count": len(blobs),
        "curated_url_count": len(sorted_urls),
        "tree_truncated": bool(tree_payload.get("truncated", False)),
    }
    return sorted_urls, summary


def classify_url_category(url: str, portal_prefix: str = "") -> tuple[int, str, str]:
    """Return (sort_order, category_key, category_label) for semantic NotebookLM grouping."""
    parsed = urlparse(url)
    domain_lower = parsed.netloc.lower()
    path = parsed.path.lower()
    portal_lower = portal_prefix.lower()

    # Special handling for Google ADK 2.x (`adk.dev` + `github.com/google/adk-python`):
    # P1: Official Docs (adk.dev), Architecture Skills & In-Repo Guides
    # P2: Official Reference Samples, Notebooks & Embedded Integration Skills
    # P3: Core SDK Source — Agents, Workflow, Sessions, Memory, Live, A2A & Runtime
    # P4: Core SDK Source — Tools, Integrations, Evaluation, Optimization, CLI & Telemetry
    if domain_lower == "adk.dev":
        return (
            1,
            "adk_docs_skills_and_guides",
            "Official Docs (adk.dev), Architecture Skills & In-Repo Guides",
        )
    if domain_lower == "github.com" and (path == "/google/adk-python" or path.startswith("/google/adk-python/")):
        if "/blob/" not in parsed.path:
            return (
                1,
                "adk_docs_skills_and_guides",
                "Official Docs (adk.dev), Architecture Skills & In-Repo Guides",
            )
        rel_after_blob = parsed.path.split("/blob/", 1)[1]
        rel = rel_after_blob.split("/", 1)[1] if "/" in rel_after_blob else ""
        if rel.startswith("src/google/adk/") and rel.endswith(".py"):
            sub_rest = rel[len("src/google/adk/") :]
            subpkg = sub_rest.split("/", 1)[0] if "/" in sub_rest else "(adk_root)"
            if subpkg in ADK_P4_SDK_SUBPACKAGES:
                return (
                    4,
                    "adk_sdk_tools_integrations_eval_and_cli",
                    "Core SDK Source — Tools, Integrations, Evaluation, Optimization, CLI & Telemetry",
                )
            return (
                3,
                "adk_sdk_core_orchestration_and_runtime",
                "Core SDK Source — Agents, Workflow, Sessions, Memory, Live, A2A & Runtime",
            )
        if rel.startswith(("contributing/samples/", "samples/")) or (rel.startswith("src/") and not rel.endswith(".py")):
            return (
                2,
                "adk_samples_notebooks_and_integration_skills",
                "Official Reference Samples, Notebooks & Embedded Integration Skills",
            )
        return (
            1,
            "adk_docs_skills_and_guides",
            "Official Docs (adk.dev), Architecture Skills & In-Repo Guides",
        )

    # Special handling for Open-Source Apache Spark (`spark.apache.org/docs/latest/`):
    # P1: Core Engine, Spark Connect, Structured Streaming, Declarative Pipelines & PySpark Guides/Hubs
    # P2: Spark SQL Reference, Data Sources & Built-In SQL Functions
    # P3: Apache Spark ML & PySpark ML — Guides & Python API Reference
    if domain_lower == "spark.apache.org" and path.startswith("/docs/latest"):
        rel = path[len("/docs/latest") :].lstrip("/")
        if (
            rel.startswith(("ml-", "mllib-"))
            or rel in ("api/python/reference/pyspark.ml.html", "api/python/reference/pyspark.mllib.html")
            or rel.startswith(("api/python/reference/api/pyspark.ml.", "api/python/reference/api/pyspark.mllib."))
        ):
            return (3, "spark_ml_and_mllib", "Apache Spark ML & PySpark ML — Guides & Python API Reference")
        if (
            rel.startswith(("sql-", "control-flow/"))
            or rel == "api/sql"
            or rel.startswith("api/sql/")
            or rel.startswith("api/python/reference/pyspark.sql/api/")
        ):
            return (2, "spark_sql_and_functions", "Spark SQL Reference, Data Sources & Built-In SQL Functions")
        return (
            1,
            "core_connect_streaming_and_pyspark",
            "Core Engine, Spark Connect, Structured Streaming, Declarative Pipelines & PySpark Guides",
        )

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
    partition_notebook_ids: dict[str, str] | None = None,
) -> dict:
    """Create the structured JSON manifest with semantic or consolidated NotebookLM partitions."""
    partitions = []
    slug = "-".join([p for p in re.split(r"[^a-zA-Z0-9]+", path_prefix) if p]) or "root"
    nb_id_map = partition_notebook_ids or {}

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
                part_id = f"P{part_idx}"
                if domain.lower() == "spark.apache.org" and path_prefix.lower().startswith("/docs/latest"):
                    if cat_key == "spark_ml_and_mllib" and sub_parts == 1:
                        suggested_title = cat_label
                    else:
                        prefix_title = custom_notebook_title or "Apache Spark 4.2"
                        suggested_title = f"{prefix_title} — {part_id}: {cat_label}{suffix}"
                else:
                    if "bigquery" in path_prefix.lower():
                        default_title = f"BigQuery Docs — {part_id}: {cat_label}{suffix}"
                    elif path_prefix.lower().startswith("/managed-spark/"):
                        default_title = f"Google Cloud Managed Service for Apache Spark — {part_id}: {cat_label}{suffix}"
                    elif domain.lower() == "adk.dev":
                        default_title = f"Google ADK 2.x — {part_id}: {cat_label}{suffix}"
                    else:
                        default_title = f"{domain} ({slug}) — {part_id}: {cat_label}{suffix}"
                    suggested_title = (
                        f"{custom_notebook_title} — {part_id}: {cat_label}{suffix}"
                        if custom_notebook_title
                        else default_title
                    )
                entry: dict = {
                    "partition_index": part_idx,
                    "partition_id": part_id,
                    "category_key": cat_key,
                    "category_label": cat_label,
                    "suggested_notebook_title": suggested_title,
                    "url_count": len(chunk),
                }
                if part_id in nb_id_map:
                    entry["notebook_id"] = nb_id_map[part_id]
                entry["urls"] = chunk
                partitions.append(entry)
                part_idx += 1
    else:
        total_parts = max(1, (len(urls) + partition_size - 1) // partition_size) if urls else 0
        for idx in range(0, len(urls), partition_size):
            part_num = (idx // partition_size) + 1
            part_id = f"P{part_num}"
            chunk = urls[idx : idx + partition_size]
            suffix = f" (Part {part_num}/{total_parts})" if total_parts > 1 else ""
            entry = {
                "partition_index": part_num,
                "partition_id": part_id,
                "category_key": "consolidated" if total_parts == 1 else "sequential",
                "category_label": "Consolidated Single Partition" if total_parts == 1 else f"Sequential Partition {part_num}",
                "suggested_notebook_title": (
                    f"{custom_notebook_title}{suffix}"
                    if custom_notebook_title
                    else f"{domain} — {slug} (Part {part_num}/{total_parts})"
                ),
                "url_count": len(chunk),
            }
            if part_id in nb_id_map:
                entry["notebook_id"] = nb_id_map[part_id]
            entry["urls"] = chunk
            partitions.append(entry)

    summary_list = []
    for p in partitions:
        s_item: dict = {
            "partition_index": p["partition_index"],
            "partition_id": p["partition_id"],
            "suggested_notebook_title": p["suggested_notebook_title"],
            "url_count": p["url_count"],
        }
        if "notebook_id" in p:
            s_item["notebook_id"] = p["notebook_id"]
        summary_list.append(s_item)

    return {
        "seed_url": seed_url,
        "domain": domain,
        "path_prefix": path_prefix,
        "method": "wget_spider",
        "wget_command": wget_command,
        "extracted_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "elapsed_seconds": elapsed_seconds,
        "timed_out_or_capped": timed_out_or_capped,
        "total_unique_urls": len(urls),
        "notebooklm_partition_size": partition_size,
        "notebooklm_partitions_count": len(partitions),
        "notebooklm_partitions_summary": summary_list,
        "urls": urls,
        "notebooklm_partitions": partitions,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Extract sub-page URLs from a documentation base URL using GNU wget --spider and write a JSON manifest for NotebookLM."
    )
    parser.add_argument("--url", required=True, help="Seed URL to spider (e.g., https://spark.apache.org/docs/latest/)")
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
    parser.add_argument(
        "--exclude-directories",
        action="append",
        default=[],
        help="Repeatable or comma-separated URL path prefixes passed to wget --exclude-directories (e.g. /docs/latest/api/scala)",
    )
    parser.add_argument(
        "--extra-seed-url",
        action="append",
        default=[],
        help="Repeatable additional seed URL (same-domain sub-portal, sibling path, or companion subdomain; supports URL::LOCAL_SITEMAP_XML)",
    )
    parser.add_argument(
        "--extra-url",
        action="append",
        default=[],
        help="Repeatable exact single-page reference URL (e.g. GitHub PROTOCOL.md spec) included without recursive spidering",
    )
    parser.add_argument(
        "--use-sitemap",
        action="store_true",
        help="Augment wget discovery by fetching sitemap.xml / sitemap-index.xml (including sub-path sitemaps) via wget -qO-",
    )
    parser.add_argument(
        "--verify-http",
        action="store_true",
        help="Concurrently verify all candidate URLs via HTTP HEAD/GET and drop any 404/broken URLs before writing the manifest",
    )
    parser.add_argument(
        "--preserve-dir-slash",
        action="store_true",
        help="Preserve trailing slashes on directory-style sub-page URLs (enabled automatically for /docs/latest/api/sql/*)",
    )
    parser.add_argument("--notebook-title", default="", help="Optional custom title prefix for the NotebookLM partition(s)")
    parser.add_argument(
        "--partition-notebook-id",
        action="append",
        default=[],
        help="Repeatable PARTITION_ID=NOTEBOOK_UUID mapping (e.g. P3=5d109c20-3294-4e42-9e5d-4b566ef57f6f) to stamp existing NotebookLM IDs",
    )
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
    parser.add_argument(
        "--exclude-pre-ga-api",
        action="store_true",
        help="Exclude pre-GA (/reference/ v1alpha*, v1beta*, v2beta*, alpha, beta) API reference endpoints while preserving stable GA and Dataflow v1b3 endpoints",
    )
    parser.add_argument(
        "--github-repo",
        action="append",
        default=[],
        help="Repeatable GitHub repository (OWNER/REPO or https://github.com/OWNER/REPO[/tree/REF]) to extract curated .md, .ipynb, and SDK/sample .py blob URLs via GitHub Git Trees API",
    )
    parser.add_argument(
        "--github-tree-file",
        action="append",
        default=[],
        help="Repeatable offline GitHub Git Trees JSON fixture path (OWNER/REPO=PATH or PATH) for deterministic offline testing of --github-repo",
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
    exclude_dirs = normalize_exclude_dirs(args.exclude_directories)

    nb_id_map: dict[str, str] = {}
    for mapping in args.partition_notebook_id:
        if "=" in mapping:
            k, v = mapping.split("=", 1)
            if k.strip() and v.strip():
                nb_id_map[k.strip()] = v.strip()

    print(f"[*] Starting GNU wget extraction on: {seed_url}")
    print(f"    Domain: {domain} | Path Prefix: {path_prefix} | Max Depth: {args.max_depth} | Max URLs: {args.max_urls} | Timeout: {args.timeout}s")

    start_wall = time.monotonic()
    discovered_set: set[str] = set()
    broken_set: set[str] = set()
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
            exclude_dirs=exclude_dirs,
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
            exclude_dirs=exclude_dirs,
            seed_html_file=tab_html.strip(),
            timeout=max(15, args.timeout),
        )
        discovered_set.update(tab_urls)
        if not wget_cmd:
            wget_cmd = tab_cmd

    in_scope_extra_seeds: list[str] = []
    cross_scope_extra_specs: list[tuple[str, str, str, str]] = []
    for raw_extra in args.extra_seed_url:
        if "::" in raw_extra:
            extra_u, extra_file = raw_extra.split("::", 1)
        else:
            extra_u, extra_file = raw_extra, ""
        extra_u = extra_u.strip()
        extra_file = extra_file.strip()
        if not extra_u:
            continue
        e_seed, e_domain, e_prefix = normalize_seed_url(extra_u, is_flat_hub=False)
        same_domain = e_domain.lower() == domain.lower()
        in_prefix = e_prefix == path_prefix or e_prefix.startswith(path_prefix.rstrip("/") + "/")
        if same_domain and in_prefix and not extra_file:
            in_scope_extra_seeds.append(e_seed)
        else:
            cross_scope_extra_specs.append((e_seed, e_domain, e_prefix, extra_file))

    if args.use_sitemap:
        discovered_set.update(
            harvest_sitemap_urls(
                domain=domain,
                path_prefix=path_prefix,
                keep_query=args.keep_query,
                include_pattern=include_pattern,
                exclude_pattern=exclude_pattern,
                exclude_dirs=exclude_dirs,
                preserve_dir_slash=args.preserve_dir_slash,
                sitemap_file=args.seed_html_file if args.seed_html_file.endswith(".xml") else "",
                timeout=max(15, args.timeout),
            )
        )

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
            exclude_dirs=exclude_dirs,
            preserve_dir_slash=args.preserve_dir_slash,
            extra_seed_urls=in_scope_extra_seeds,
            out_broken_urls=broken_set,
        )
        discovered_set.update(spider_urls)
        if broken_set:
            discovered_set.difference_update(broken_set)
        wget_cmd = spider_cmd

    for e_seed, e_domain, e_prefix, e_file in cross_scope_extra_specs:
        if args.use_sitemap or e_file.endswith(".xml"):
            discovered_set.update(
                harvest_sitemap_urls(
                    domain=e_domain,
                    path_prefix=e_prefix,
                    keep_query=args.keep_query,
                    include_pattern=include_pattern,
                    exclude_pattern=exclude_pattern,
                    exclude_dirs=exclude_dirs if e_domain.lower() == domain.lower() else None,
                    preserve_dir_slash=args.preserve_dir_slash,
                    sitemap_file=e_file if e_file.endswith(".xml") else "",
                    timeout=max(15, args.timeout),
                )
            )
        if not args.hub_only and not e_file:
            e_broken: set[str] = set()
            e_urls, _, _, e_capped = run_wget_spider(
                seed_url=e_seed,
                domain=e_domain,
                path_prefix=e_prefix,
                max_depth=args.max_depth,
                max_urls=args.max_urls,
                wait_seconds=args.wait,
                timeout_seconds=args.timeout,
                keep_query=args.keep_query,
                respect_robots=not args.ignore_robots,
                include_pattern=include_pattern,
                exclude_pattern=exclude_pattern,
                exclude_dirs=exclude_dirs if e_domain.lower() == domain.lower() else None,
                preserve_dir_slash=args.preserve_dir_slash,
                out_broken_urls=e_broken,
            )
            discovered_set.update(e_urls)
            if e_broken:
                broken_set.update(e_broken)
                discovered_set.difference_update(e_broken)
            capped = capped or e_capped

    if args.merge_manifest:
        merge_data = json.loads(Path(args.merge_manifest).read_text(encoding="utf-8"))
        merge_re = re.compile(args.merge_manifest_regex) if args.merge_manifest_regex else None
        for cand in merge_data.get("urls", []):
            # Intentionally omit `exclude_dirs` here so curated manifests (e.g. `spark-ml-docs-urls.json`) merge cleanly
            canon = canonicalize_url(
                cand,
                domain,
                path_prefix,
                keep_query=args.keep_query,
                include_pattern=include_pattern,
                exclude_pattern=exclude_pattern,
                preserve_dir_slash=args.preserve_dir_slash,
            )
            if canon is None and args.include_external_body_links:
                canon = canonicalize_external_body_url(
                    cand,
                    keep_query=args.keep_query,
                    include_pattern=include_pattern,
                    exclude_pattern=exclude_pattern,
                )
            if canon and canon not in broken_set and (merge_re is None or merge_re.search(canon)):
                discovered_set.add(canon)

    for raw_single in args.extra_url:
        single_clean = raw_single.strip()
        if not single_clean:
            continue
        canon_single = canonicalize_external_body_url(
            single_clean,
            keep_query=args.keep_query,
            include_pattern=include_pattern,
            exclude_pattern=exclude_pattern,
        )
        if canon_single and canon_single not in broken_set:
            discovered_set.add(canon_single)

    github_tree_map: dict[str, str] = {}
    default_github_tree_file = ""
    for raw_tf in args.github_tree_file:
        tf_clean = raw_tf.strip()
        if not tf_clean:
            continue
        if "=" in tf_clean:
            tf_k, tf_v = tf_clean.split("=", 1)
            tf_owner, tf_repo, _ = parse_github_repo_spec(tf_k)
            github_tree_map[f"{tf_owner}/{tf_repo}".lower()] = tf_v.strip()
        else:
            default_github_tree_file = tf_clean

    github_repo_summaries: list[dict[str, object]] = []
    github_verified_set: set[str] = set()
    for gh_spec in args.github_repo:
        gh_clean = gh_spec.strip()
        if not gh_clean:
            continue
        gh_owner, gh_repo, _ = parse_github_repo_spec(gh_clean)
        gh_key = f"{gh_owner}/{gh_repo}".lower()
        tf_path = github_tree_map.get(gh_key, default_github_tree_file)
        gh_urls, gh_summary = harvest_github_repo_urls(
            gh_clean,
            tree_file=tf_path,
            timeout=max(20, args.timeout),
        )
        github_repo_summaries.append(gh_summary)
        github_verified_set.update(gh_urls)
        discovered_set.update(gh_urls)
        print(
            f"[*] Harvested {gh_summary['curated_url_count']} curated GitHub URLs from {gh_summary['full_name']} "
            f"(branch={gh_summary['branch']}, raw_blobs={gh_summary['raw_blob_count']})"
        )

    if args.exclude_pre_ga_api:
        discovered_set = {u for u in discovered_set if not is_pre_ga_api_reference_url(u)}

    urls = sorted(strip_devsite_redirect_aliases(discovered_set))
    http_dropped: list[dict[str, object]] = []
    if args.verify_http and urls:
        urls_to_check = [u for u in urls if u not in github_verified_set]
        preverified_gh = [u for u in urls if u in github_verified_set]
        checked_valid, http_dropped = verify_urls_http(urls_to_check)
        urls = sorted(set(checked_valid) | set(preverified_gh))
        if http_dropped:
            print(f"[*] --verify-http dropped {len(http_dropped)} non-2xx/3xx URL(s).")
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
        partition_notebook_ids=nb_id_map,
    )
    if github_repo_summaries:
        manifest["method"] = "wget_spider_and_github_git_trees_api"
        manifest["github_repositories"] = github_repo_summaries
    if args.extra_seed_url:
        manifest["extra_seed_urls"] = args.extra_seed_url
    if args.extra_url:
        manifest["extra_urls"] = args.extra_url
    if args.use_sitemap:
        manifest["used_sitemap"] = True
    if args.verify_http:
        manifest["http_verified"] = True
        manifest["http_dropped_count"] = len(http_dropped)
        if http_dropped:
            manifest["http_dropped_sample"] = http_dropped[:25]
    if exclude_dirs:
        manifest["excluded_directories"] = exclude_dirs
    if args.devsite_nav_section:
        manifest["devsite_nav_sections"] = args.devsite_nav_section
    if args.exclude_pre_ga_api:
        manifest["excluded_pre_ga_api"] = True

    output_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"[+] Extracted {manifest['total_unique_urls']} unique URLs in {elapsed}s across {manifest['notebooklm_partitions_count']} NotebookLM partition(s):")
    for p in manifest["notebooklm_partitions_summary"]:
        print(f"    - P{p['partition_index']}: {p['suggested_notebook_title']} ({p['url_count']} URLs)")
    print(f"[+] Saved JSON manifest to: {output_path.resolve()}")


if __name__ == "__main__":
    main()
