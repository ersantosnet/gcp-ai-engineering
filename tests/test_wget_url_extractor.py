"""Unit tests for .gemini/skills/wget-url-extractor/scripts/extract_urls_wget.py."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import types
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = REPO_ROOT / ".gemini" / "skills" / "wget-url-extractor"
EXTRACT_SCRIPT = SKILL_DIR / "scripts" / "extract_urls_wget.py"


def _load_extractor_module() -> types.ModuleType:
    prev = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location("_extract_urls_wget_test_mod", EXTRACT_SCRIPT)
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.dont_write_bytecode = prev


def test_normalize_and_match_exclude_dirs() -> None:
    mod = _load_extractor_module()
    excl = mod.normalize_exclude_dirs(
        [
            "/docs/latest/api/scala,/docs/latest/api/java/",
            "docs/latest/api/R",
            "/docs/latest/api/scala",
            "   ",
        ]
    )
    assert excl == [
        "/docs/latest/api/scala",
        "/docs/latest/api/java",
        "/docs/latest/api/R",
    ]
    assert mod.is_excluded_dir("/docs/latest/api/scala", excl) is True
    assert mod.is_excluded_dir("/docs/latest/api/scala/org/apache/spark/SparkContext.html", excl) is True
    assert mod.is_excluded_dir("/docs/latest/api/java/index.html", excl) is True
    assert mod.is_excluded_dir("/docs/latest/api/scalax/index.html", excl) is False
    assert mod.is_excluded_dir("/docs/latest/api/python/index.html", excl) is False


def test_canonicalize_url_filters_inline_js_sphinx_noise_and_preserves_mkdocs_slashes() -> None:
    mod = _load_extractor_module()
    excl = ["/docs/latest/api/scala", "/docs/latest/api/python/reference/pyspark.pandas/api"]

    # Rejects malformed inline JS fragments found in Sphinx searchtools scripts
    assert (
        mod.canonicalize_url(
            "https://spark.apache.org/docs/latest/api/python/getting_started/):g).split(x=1)",
            "spark.apache.org",
            "/docs/latest/",
            exclude_dirs=excl,
        )
        is None
    )

    # Rejects Sphinx _sources, search/index noise, and excluded directories
    for noisy in (
        "https://spark.apache.org/docs/latest/api/python/_sources/index.rst.txt",
        "https://spark.apache.org/docs/latest/api/python/search.html",
        "https://spark.apache.org/docs/latest/api/python/genindex.html",
        "https://spark.apache.org/docs/latest/api/python/objects.inv",
        "https://spark.apache.org/docs/latest/api/scala/org/apache/spark/index.html",
        "https://spark.apache.org/docs/latest/api/python/reference/pyspark.pandas/api/pyspark.pandas.DataFrame.html",
    ):
        assert mod.canonicalize_url(noisy, "spark.apache.org", "/docs/latest/", exclude_dirs=excl) is None

    # Preserves trailing slashes on MkDocs `/docs/latest/api/sql/*/` pages
    assert (
        mod.canonicalize_url(
            "https://spark.apache.org/docs/latest/api/sql/variant-functions/#parse_json",
            "spark.apache.org",
            "/docs/latest/",
            exclude_dirs=excl,
        )
        == "https://spark.apache.org/docs/latest/api/sql/variant-functions/"
    )
    assert (
        mod.canonicalize_url(
            "https://spark.apache.org/docs/latest/api/sql/",
            "spark.apache.org",
            "/docs/latest/",
            exclude_dirs=excl,
        )
        == "https://spark.apache.org/docs/latest/api/sql/"
    )

    # Strips trailing slash on regular non-directory DevSite sub-pages unless preserve_dir_slash=True
    assert (
        mod.canonicalize_url(
            "https://docs.cloud.google.com/bigquery/docs/introduction/?hl=en",
            "docs.cloud.google.com",
            "/bigquery/docs/",
        )
        == "https://docs.cloud.google.com/bigquery/docs/introduction"
    )


def test_parse_wget_broken_urls_extracts_inline_and_summary_404s() -> None:
    mod = _load_extractor_module()
    sample_log = """
2026-11-05 22:14:58 URL: https://spark.apache.org/docs/latest/ 200 OK
https://spark.apache.org/docs/latest/sql-pipe-syntax.html:
Remote file does not exist -- broken link!!!
https://spark.apache.org/docs/latest/rg/apache/spark/api/python/Converter.html:
2026-11-05 22:15:01 ERROR 404: Not Found.
Found 3 broken links.

https://spark.apache.org/docs/latest/sql-pipe-syntax.html
https://spark.apache.org/docs/latest/rg/apache/spark/api/python/Converter.html
https://spark.apache.org/docs/latest/sql-ref-datatypes.md

FINISHED --2026-11-05 22:15:05--
"""
    broken = mod.parse_wget_broken_urls(sample_log)
    assert broken == {
        "https://spark.apache.org/docs/latest/sql-pipe-syntax.html",
        "https://spark.apache.org/docs/latest/rg/apache/spark/api/python/Converter.html",
        "https://spark.apache.org/docs/latest/sql-ref-datatypes.md",
    }
    assert "https://spark.apache.org/docs/latest/" not in broken


def test_strip_devsite_redirect_aliases_deduplicates_index_slash_and_html_aliases() -> None:
    mod = _load_extractor_module()
    raw = {
        "https://spark.apache.org/docs/latest/",
        "https://spark.apache.org/docs/latest/index.html",
        "https://spark.apache.org/docs/latest/api/python",
        "https://spark.apache.org/docs/latest/api/python/index.html",
        "https://spark.apache.org/docs/latest/api/sql/",
        "https://spark.apache.org/docs/latest/api/sql/index.html",
        "https://spark.apache.org/docs/latest/api/sql/agg-functions",
        "https://spark.apache.org/docs/latest/api/sql/agg-functions/",
        "https://spark.apache.org/docs/latest/ml-guide",
        "https://spark.apache.org/docs/latest/ml-guide.html",
        "https://docs.cloud.google.com/managed-spark/docs/reference/rest/index",
    }
    deduped = mod.strip_devsite_redirect_aliases(raw)
    assert deduped == {
        "https://spark.apache.org/docs/latest/",
        "https://spark.apache.org/docs/latest/api/python/index.html",
        "https://spark.apache.org/docs/latest/api/sql/",
        "https://spark.apache.org/docs/latest/api/sql/agg-functions/",
        "https://spark.apache.org/docs/latest/ml-guide.html",
        "https://docs.cloud.google.com/managed-spark/docs/reference/rest",
    }


def test_apache_spark_semantic_partitioning_and_notebook_ids() -> None:
    mod = _load_extractor_module()
    urls = sorted(
        [
            "https://spark.apache.org/docs/latest/",
            "https://spark.apache.org/docs/latest/spark-connect-overview.html",
            "https://spark.apache.org/docs/latest/structured-streaming-programming-guide.html",
            "https://spark.apache.org/docs/latest/declarative-pipelines-programming-guide.html",
            "https://spark.apache.org/docs/latest/api/python/getting_started/index.html",
            "https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/dataframe.html",
            "https://spark.apache.org/docs/latest/sql-programming-guide.html",
            "https://spark.apache.org/docs/latest/sql-data-sources-parquet.html",
            "https://spark.apache.org/docs/latest/control-flow/if-stmt.html",
            "https://spark.apache.org/docs/latest/api/sql/",
            "https://spark.apache.org/docs/latest/api/sql/variant-functions/",
            "https://spark.apache.org/docs/latest/ml-guide.html",
            "https://spark.apache.org/docs/latest/mllib-guide.html",
            "https://spark.apache.org/docs/latest/api/python/reference/pyspark.ml.html",
            "https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.ml.Pipeline.html",
            "https://spark.apache.org/docs/latest/api/python/reference/api/pyspark.mllib.evaluation.MultilabelMetrics.html",
        ]
    )
    manifest = mod.build_manifest(
        seed_url="https://spark.apache.org/docs/latest/",
        domain="spark.apache.org",
        path_prefix="/docs/latest/",
        urls=urls,
        wget_command="wget --spider https://spark.apache.org/docs/latest/",
        elapsed_seconds=12.34,
        timed_out_or_capped=False,
        partition_size=500,
        semantic_partitions=True,
        partition_notebook_ids={"P3": "5d109c20-3294-4e42-9e5d-4b566ef57f6f"},
    )
    assert manifest["notebooklm_partitions_count"] == 3
    p1, p2, p3 = manifest["notebooklm_partitions"]

    assert p1["partition_id"] == "P1"
    assert p1["suggested_notebook_title"] == (
        "Apache Spark 4.2 — P1: Core Engine, Spark Connect, Structured Streaming, Declarative Pipelines & PySpark Guides"
    )
    assert p1["url_count"] == 6
    assert "notebook_id" not in p1

    assert p2["partition_id"] == "P2"
    assert p2["suggested_notebook_title"] == (
        "Apache Spark 4.2 — P2: Spark SQL Reference, Data Sources & Built-In SQL Functions"
    )
    assert p2["url_count"] == 5
    assert "notebook_id" not in p2

    assert p3["partition_id"] == "P3"
    assert p3["suggested_notebook_title"] == "Apache Spark ML & PySpark ML — Guides & Python API Reference"
    assert p3["url_count"] == 5
    assert p3["notebook_id"] == "5d109c20-3294-4e42-9e5d-4b566ef57f6f"
    assert manifest["notebooklm_partitions_summary"][2]["notebook_id"] == "5d109c20-3294-4e42-9e5d-4b566ef57f6f"


def test_cli_offline_hub_mode_leaves_zero_pycache_files(tmp_path: Path) -> None:
    sample_html = tmp_path / "hub.html"
    sample_html.write_text(
        """
        <html><body>
          <nav class="devsite-book-nav">
            <ul>
              <li class="devsite-nav-heading">Govern</li>
              <li><a href="/bigquery/docs/column-level-security">CLS</a></li>
              <li><a href="/bigquery/docs/row-access-policies">RLS</a></li>
            </ul>
          </nav>
          <div class="devsite-article-body">
            <a href="/bigquery/docs/data-masking">Masking</a>
          </div>
        </body></html>
        """,
        encoding="utf-8",
    )
    out_json = tmp_path / "out.json"
    subprocess.run(  # noqa: S603
        [
            sys.executable,
            str(EXTRACT_SCRIPT),
            "--url",
            "https://docs.cloud.google.com/bigquery/docs/data-governance",
            "--devsite-nav-section",
            "Govern",
            "--include-body-links",
            "--hub-only",
            "--seed-html-file",
            str(sample_html),
            "--partition-notebook-id",
            "P1=test-uuid-1234",
            "--output",
            str(out_json),
        ],
        check=True,
    )
    data = json.loads(out_json.read_text(encoding="utf-8"))
    assert data["total_unique_urls"] == 4
    assert data["notebooklm_partitions"][0]["notebook_id"] == "test-uuid-1234"
    assert not (EXTRACT_SCRIPT.parent / "__pycache__").exists()
    assert list(SKILL_DIR.rglob("*.pyc")) == []


def test_build_sitemap_candidates_covers_subpath_and_astro_sitemap_index() -> None:
    mod = _load_extractor_module()
    subpath_cands = mod.build_sitemap_candidates("delta-io.github.io", "/delta-rs/latest/")
    assert subpath_cands[:3] == [
        "https://delta-io.github.io/delta-rs/latest/sitemap.xml",
        "https://delta-io.github.io/delta-rs/latest/sitemap-index.xml",
        "https://delta-io.github.io/delta-rs/sitemap.xml",
    ]
    assert "https://delta-io.github.io/sitemap-index.xml" in subpath_cands

    root_cands = mod.build_sitemap_candidates("docs.delta.io", "/")
    assert root_cands == [
        "https://docs.delta.io/sitemap.xml",
        "https://docs.delta.io/sitemap-index.xml",
        "https://docs.delta.io/sitemap_index.xml",
    ]


def test_canonicalize_url_filters_netlify_and_extensionless_sphinx_noise_preserving_guide_search() -> None:
    mod = _load_extractor_module()
    for noisy in (
        "https://docs.delta.io/.netlify/images?url=/hero.png",
        "https://docs.delta.io/api/latest/python/spark/genindex",
        "https://docs.delta.io/api/latest/python/spark/py-modindex",
        "https://docs.delta.io/api/latest/python/spark/np-modindex",
        "https://docs.delta.io/api/latest/python/spark/search",
    ):
        assert mod.canonicalize_url(noisy, "docs.delta.io", "/") is None

    # Genuine non-API `/search` guides and PySpark API root remain intact
    assert mod.canonicalize_url("https://docs.delta.io/api/latest/python/spark/", "docs.delta.io", "/") == (
        "https://docs.delta.io/api/latest/python/spark"
    )
    assert mod.canonicalize_url("https://docs.cloud.google.com/vertex-ai/docs/search", "docs.cloud.google.com", "/vertex-ai/docs/") == (
        "https://docs.cloud.google.com/vertex-ai/docs/search"
    )


def test_offline_sitemap_index_and_extra_url_protocol_specs(tmp_path: Path) -> None:
    child_xml = tmp_path / "sitemap-0.xml"
    child_xml.write_text(
        """<?xml version="1.0" encoding="UTF-8"?>
        <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
          <url><loc>https://docs.delta.io/</loc></url>
          <url><loc>https://docs.delta.io/delta-uniform/</loc></url>
          <url><loc>https://docs.delta.io/delta-deletion-vectors/</loc></url>
          <url><loc>https://docs.delta.io/.netlify/images</loc></url>
        </urlset>
        """,
        encoding="utf-8",
    )
    index_xml = tmp_path / "sitemap-index.xml"
    index_xml.write_text(
        f"""<?xml version="1.0" encoding="UTF-8"?>
        <sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
          <sitemap><loc>{child_xml.as_uri()}</loc></sitemap>
        </sitemapindex>
        """,
        encoding="utf-8",
    )
    drs_xml = tmp_path / "delta-rs-sitemap.xml"
    drs_xml.write_text(
        """<?xml version="1.0" encoding="UTF-8"?>
        <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
          <url><loc>https://delta-io.github.io/delta-rs/latest/</loc></url>
          <url><loc>https://delta-io.github.io/delta-rs/latest/api/delta_table/</loc></url>
          <url><loc>https://delta-io.github.io/delta-rs/latest/latest/</loc></url>
        </urlset>
        """,
        encoding="utf-8",
    )
    out_json = tmp_path / "delta-manifest.json"
    subprocess.run(  # noqa: S603
        [
            sys.executable,
            str(EXTRACT_SCRIPT),
            "--url",
            "https://docs.delta.io/",
            "--use-sitemap",
            "--hub-only",
            "--seed-html-file",
            str(index_xml),
            "--extra-seed-url",
            f"https://delta-io.github.io/delta-rs/latest/::{drs_xml}",
            "--extra-url",
            "https://github.com/delta-io/delta/blob/master/PROTOCOL.md",
            "--extra-url",
            "https://github.com/delta-io/delta-sharing/blob/main/PROTOCOL.md",
            "--exclude-regex",
            r"/latest/latest$",
            "--no-semantic-partitions",
            "--notebook-title",
            "Delta Lake — Official Docs, Protocol Specs & Python Reference",
            "--output",
            str(out_json),
        ],
        check=True,
    )
    data = json.loads(out_json.read_text(encoding="utf-8"))
    assert data["urls"] == [
        "https://delta-io.github.io/delta-rs/latest/",
        "https://delta-io.github.io/delta-rs/latest/api/delta_table",
        "https://docs.delta.io/",
        "https://docs.delta.io/delta-deletion-vectors",
        "https://docs.delta.io/delta-uniform",
        "https://github.com/delta-io/delta-sharing/blob/main/PROTOCOL.md",
        "https://github.com/delta-io/delta/blob/master/PROTOCOL.md",
    ]
    assert data["notebooklm_partitions_count"] == 1
    assert data["extra_urls"] == [
        "https://github.com/delta-io/delta/blob/master/PROTOCOL.md",
        "https://github.com/delta-io/delta-sharing/blob/main/PROTOCOL.md",
    ]
    assert not (EXTRACT_SCRIPT.parent / "__pycache__").exists()
    assert list(SKILL_DIR.rglob("*.pyc")) == []
