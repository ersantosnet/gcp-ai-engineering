"""Unit tests for .gemini/skills/wget-url-extractor/scripts/extract_urls_wget.py."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import types
from pathlib import Path

import pytest

from tests.conftest import make_unittest_loader, resolve_harness_path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = resolve_harness_path("skills", "wget-url-extractor")
EXTRACT_SCRIPT = SKILL_DIR / "scripts" / "extract_urls_wget.py"


def _load_extractor_module() -> types.ModuleType:
    if not EXTRACT_SCRIPT.is_file():
        pytest.skip(f"Missing local skill script: {EXTRACT_SCRIPT}")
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


@pytest.fixture(autouse=True)
def _require_extractor_script() -> None:
    if not EXTRACT_SCRIPT.is_file():
        pytest.skip(f"Missing local skill script: {EXTRACT_SCRIPT}")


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


def test_is_pre_ga_api_reference_url_and_cli_flag(tmp_path: Path) -> None:
    mod = _load_extractor_module()
    for pre_ga in (
        "https://docs.cloud.google.com/tpu/docs/reference/rest/v2alpha1/projects.locations.nodes",
        "https://docs.cloud.google.com/document-ai/docs/reference/rest/v1beta3/projects.locations.processors",
        "https://docs.cloud.google.com/speech-to-text/docs/reference/rest/v1p1beta1/speech/recognize",
        "https://docs.cloud.google.com/composer/docs/reference/rest/v1beta1/projects.locations.environments",
        "https://docs.cloud.google.com/cloud-assist/reference/rest/alpha/overview",
    ):
        assert mod.is_pre_ga_api_reference_url(pre_ga) is True

    for stable_or_guide in (
        "https://docs.cloud.google.com/document-ai/docs/reference/rest/v1/projects.locations.processors",
        "https://docs.cloud.google.com/dataflow/docs/reference/rest/v1b3/projects.locations.jobs",
        "https://docs.cloud.google.com/generative-ai-app-builder/docs/reference/rpc/a2a.v1",
        "https://docs.cloud.google.com/composer/docs/composer-3/beta-features-guide",
    ):
        assert mod.is_pre_ga_api_reference_url(stable_or_guide) is False

    sample_html = tmp_path / "api_hub.html"
    sample_html.write_text(
        """
        <html><body>
          <nav class="devsite-book-nav"><ul>
            <li class="devsite-nav-heading">APIs</li>
            <li><a href="/dataflow/docs/reference/rest/v1b3/projects.jobs">v1b3 Jobs</a></li>
            <li><a href="/dataflow/docs/reference/rest/v1beta3/projects.jobs">v1beta3 Jobs</a></li>
          </ul></nav>
        </body></html>
        """,
        encoding="utf-8",
    )
    out_json = tmp_path / "api_out.json"
    subprocess.run(  # noqa: S603
        [
            sys.executable,
            str(EXTRACT_SCRIPT),
            "--url",
            "https://docs.cloud.google.com/dataflow/docs/apis",
            "--devsite-nav-section",
            "APIs",
            "--hub-only",
            "--seed-html-file",
            str(sample_html),
            "--exclude-pre-ga-api",
            "--output",
            str(out_json),
        ],
        check=True,
    )
    data = json.loads(out_json.read_text(encoding="utf-8"))
    assert data["excluded_pre_ga_api"] is True
    assert "https://docs.cloud.google.com/dataflow/docs/reference/rest/v1b3/projects.jobs" in data["urls"]
    assert "https://docs.cloud.google.com/dataflow/docs/reference/rest/v1beta3/projects.jobs" not in data["urls"]
    assert not (EXTRACT_SCRIPT.parent / "__pycache__").exists()
    assert list(SKILL_DIR.rglob("*.pyc")) == []


def test_adk_index_md_dedup_and_offline_github_repo_4_partitions(tmp_path: Path) -> None:
    mod = _load_extractor_module()
    assert mod.parse_github_repo_spec("google/adk-python") == ("google", "adk-python", "")
    assert mod.parse_github_repo_spec("https://github.com/google/adk-python/tree/v2.14.0") == (
        "google",
        "adk-python",
        "v2.14.0",
    )

    adk_sitemap = tmp_path / "adk-sitemap.xml"
    adk_sitemap.write_text(
        """<?xml version="1.0" encoding="UTF-8"?>
        <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
          <url><loc>https://adk.dev/</loc></url>
          <url><loc>https://adk.dev/index.md</loc></url>
          <url><loc>https://adk.dev/get-started/</loc></url>
          <url><loc>https://adk.dev/get-started/index.md</loc></url>
          <url><loc>https://adk.dev/workflows/</loc></url>
          <url><loc>https://adk.dev/api-reference/python/</loc></url>
          <url><loc>https://adk.dev/api-reference/typescript/classes/LlmAgent.html</loc></url>
        </urlset>
        """,
        encoding="utf-8",
    )

    gh_tree = tmp_path / "adk-python-tree.json"
    gh_tree.write_text(
        json.dumps(
            {
                "default_branch": "main",
                "truncated": False,
                "tree": [
                    {"path": "README.md", "type": "blob", "size": 1200},
                    {"path": "llms-full.txt", "type": "blob", "size": 500000},
                    {"path": "pyproject.toml", "type": "blob", "size": 2500},
                    {"path": ".agents/skills/adk-agent-builder/SKILL.md", "type": "blob", "size": 3100},
                    {"path": "docs/guides/agents/llm_agent/index.md", "type": "blob", "size": 4200},
                    {"path": "src/google/adk/integrations/bigquery/skills/bigquery-ai-ml/SKILL.md", "type": "blob", "size": 2900},
                    {"path": "src/google/adk/workflow/__init__.py", "type": "blob", "size": 650},
                    {"path": "src/google/adk/workflow/_node.py", "type": "blob", "size": 8400},
                    {"path": "src/google/adk/tools/skill_toolset.py", "type": "blob", "size": 6100},
                    {"path": "src/google/adk/evaluation/evaluator.py", "type": "blob", "size": 5200},
                    {"path": "contributing/samples/hello_world/README.md", "type": "blob", "size": 900},
                    {"path": "contributing/samples/hello_world/agent.py", "type": "blob", "size": 1500},
                    {"path": "contributing/samples/hello_world/helper_util.py", "type": "blob", "size": 800},
                    {"path": "contributing/samples/integrations/gepa/gepa.ipynb", "type": "blob", "size": 9200},
                    {"path": "tests/unittests/workflow/test_workflow.py", "type": "blob", "size": 4100},
                    {"path": ".github/workflows/ci.yml", "type": "blob", "size": 1100},
                ],
            }
        ),
        encoding="utf-8",
    )

    out_json = tmp_path / "google-adk-2x-urls.json"
    subprocess.run(  # noqa: S603
        [
            sys.executable,
            str(EXTRACT_SCRIPT),
            "--url",
            "https://adk.dev/",
            "--use-sitemap",
            "--hub-only",
            "--preserve-dir-slash",
            "--seed-html-file",
            str(adk_sitemap),
            "--exclude-directories",
            "/api-reference/typescript,/api-reference/java,/api-reference/kotlin",
            "--github-repo",
            "https://github.com/google/adk-python",
            "--github-tree-file",
            f"google/adk-python={gh_tree}",
            "--partition-size",
            "500",
            "--notebook-title",
            "Google ADK 2.x",
            "--output",
            str(out_json),
        ],
        check=True,
    )

    data = json.loads(out_json.read_text(encoding="utf-8"))
    assert data["method"] == "wget_spider_and_github_git_trees_api"
    assert data["notebooklm_partitions_count"] == 4
    urls = set(data["urls"])

    # Deduplicated adk.dev /index.md mirrors & excluded TypeScript API ref
    assert "https://adk.dev/get-started/" in urls
    assert "https://adk.dev/get-started/index.md" not in urls
    assert "https://adk.dev/index.md" not in urls
    assert "https://adk.dev/api-reference/typescript/classes/LlmAgent.html" not in urls

    # Preserved GitHub index.md, _node.py, SKILL.md, sample agent.py & .ipynb; dropped tests & helpers
    assert "https://github.com/google/adk-python/blob/main/docs/guides/agents/llm_agent/index.md" in urls
    assert "https://github.com/google/adk-python/blob/main/src/google/adk/workflow/_node.py" in urls
    assert "https://github.com/google/adk-python/blob/main/contributing/samples/hello_world/agent.py" in urls
    assert "https://github.com/google/adk-python/blob/main/contributing/samples/hello_world/helper_util.py" not in urls
    assert "https://github.com/google/adk-python/blob/main/tests/unittests/workflow/test_workflow.py" not in urls
    assert "https://github.com/google/adk-python/blob/main/llms-full.txt" not in urls
    assert "https://github.com/google/adk-python/blob/main/pyproject.toml" not in urls

    parts = {p["partition_id"]: set(p["urls"]) for p in data["notebooklm_partitions"]}
    assert "https://adk.dev/workflows/" in parts["P1"]
    assert "https://github.com/google/adk-python/blob/main/.agents/skills/adk-agent-builder/SKILL.md" in parts["P1"]
    assert "https://github.com/google/adk-python/blob/main/contributing/samples/hello_world/agent.py" in parts["P2"]
    assert "https://github.com/google/adk-python/blob/main/src/google/adk/integrations/bigquery/skills/bigquery-ai-ml/SKILL.md" in parts["P2"]
    assert "https://github.com/google/adk-python/blob/main/src/google/adk/workflow/_node.py" in parts["P3"]
    assert "https://github.com/google/adk-python/blob/main/src/google/adk/tools/skill_toolset.py" in parts["P4"]
    assert not (EXTRACT_SCRIPT.parent / "__pycache__").exists()
    assert list(SKILL_DIR.rglob("*.pyc")) == []


def test_dedupe_pre_ga_api_preserves_unique_preview_resources(tmp_path: Path) -> None:
    mod = _load_extractor_module()
    raw = {
        "https://docs.cloud.google.com/agent-registry/overview",
        "https://docs.cloud.google.com/agent-registry/reference/rest/v1/projects.locations.agents/get",
        "https://docs.cloud.google.com/agent-registry/reference/rest/v1alpha/projects.locations.agents/get",
        "https://docs.cloud.google.com/agent-registry/reference/rest/v1alpha/projects.locations.skills/create",
        "https://docs.cloud.google.com/agent-registry/reference/rpc/google.cloud.agentregistry.v1",
        "https://docs.cloud.google.com/agent-registry/reference/rpc/google.cloud.agentregistry.v1alpha",
    }
    deduped = mod.dedupe_pre_ga_api_duplicates(raw)
    assert "https://docs.cloud.google.com/agent-registry/reference/rest/v1/projects.locations.agents/get" in deduped
    assert "https://docs.cloud.google.com/agent-registry/reference/rest/v1alpha/projects.locations.agents/get" not in deduped
    assert "https://docs.cloud.google.com/agent-registry/reference/rest/v1alpha/projects.locations.skills/create" in deduped
    assert "https://docs.cloud.google.com/agent-registry/reference/rpc/google.cloud.agentregistry.v1alpha" in deduped

    sample_html = tmp_path / "ar_hub.html"
    sample_html.write_text(
        """
        <html><body>
          <nav class="devsite-book-nav"><ul>
            <li class="devsite-nav-heading">REST</li>
            <li><a href="/agent-registry/reference/rest/v1/projects.locations.agents">v1 Agents</a></li>
            <li><a href="/agent-registry/reference/rest/v1alpha/projects.locations.agents">v1alpha Agents</a></li>
            <li><a href="/agent-registry/reference/rest/v1alpha/projects.locations.skills">v1alpha Skills</a></li>
          </ul></nav>
        </body></html>
        """,
        encoding="utf-8",
    )
    out_json = tmp_path / "ar_out.json"
    subprocess.run(  # noqa: S603
        [
            sys.executable,
            str(EXTRACT_SCRIPT),
            "--url",
            "https://docs.cloud.google.com/agent-registry/apis",
            "--devsite-nav-section",
            "REST",
            "--hub-only",
            "--seed-html-file",
            str(sample_html),
            "--dedupe-pre-ga-api",
            "--output",
            str(out_json),
        ],
        check=True,
    )
    data = json.loads(out_json.read_text(encoding="utf-8"))
    assert data["deduped_pre_ga_api"] is True
    assert "https://docs.cloud.google.com/agent-registry/reference/rest/v1/projects.locations.agents" in data["urls"]
    assert "https://docs.cloud.google.com/agent-registry/reference/rest/v1alpha/projects.locations.skills" in data["urls"]
    assert "https://docs.cloud.google.com/agent-registry/reference/rest/v1alpha/projects.locations.agents" not in data["urls"]
    assert not (EXTRACT_SCRIPT.parent / "__pycache__").exists()
    assert list(SKILL_DIR.rglob("*.pyc")) == []


load_tests = make_unittest_loader(__file__)

