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
"""Structural integrity tests for the full BigQuery AI, ML & BigFrames workshop."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path
from typing import Any

from _bq_ai_test_helpers import WORKSHOP_ROOT

EXPECTED_HUB_FILES: dict[str, tuple[str, ...]] = {
    "lectures": (
        "README.md",
        "01_generative_ai_and_managed_sql.md",
        "02_unstructured_multimodal_and_document_intelligence.md",
        "03_embeddings_ai_indexes_vector_search_and_rag.md",
        "04_bigquery_ml_and_tabfm_foundation_models.md",
        "05_time_series_timesfm3_and_anomaly_detection.md",
        "06_bigquery_dataframes_bigframes_python.md",
        "07_colab_enterprise_biglake_spark_and_graphrag.md",
        "08_mlops_feature_serving_monitoring_and_safety_gates.md",
        "09_agentic_bigquery_mcp_skills_and_capstone.md",
    ),
    "architectures": (
        "README.md",
        "00_gold_standard_workshop_blueprint.md",
        "01_genai_sql_and_model_routing_adr.md",
        "02_unstructured_objectref_and_docai_adr.md",
        "03_embeddings_ai_index_and_twostage_rag_adr.md",
        "04_bqml_transform_and_tabfm_adr.md",
        "05_timesfm3_multivariate_and_arima_adr.md",
        "06_bigframes_partial_ordering_and_multimodal_adr.md",
        "07_biglake_spark_procedures_and_graphrag_adr.md",
        "08_mlops_dlp_before_model_armor_adr.md",
        "09_agentic_mcp_adk2_workflow_and_studio_adr.md",
    ),
    "cheatsheets": (
        "README.md",
        "01_genai_sql_and_pipe_syntax_matrix.md",
        "02_unstructured_objectref_and_docai_reference.md",
        "03_vector_ai_index_search_and_rank_matrix.md",
        "04_bqml_tabfm_and_timesfm3_decision_guide.md",
        "05_bigframes_bbq_and_blob_accessor_reference.md",
        "06_finops_quotas_iam_and_vpc_sc_checklist.md",
        "07_managed_mcp_agent_skills_and_safety_gates.md",
    ),
    "slides": (
        "README.md",
        "01_genai_sql_multimodal_and_rag_deck.md",
        "02_bqml_tabfm_timesfm3_and_bigframes_deck.md",
        "03_lakehouse_graphrag_mlops_and_agentic_mcp_deck.md",
    ),
    "references": ("README.md",),
}

EXPECTED_MODULE_BUCKETS: dict[str, int] = {
    "01_generative_ai_and_managed_sql": 29,
    "02_unstructured_and_multimodal_processing": 25,
    "03_embeddings_vector_search_and_rag": 36,
    "04_bigquery_ml_and_foundation_models": 94,
    "05_time_series_forecasting_and_anomalies": 30,
    "06_bigquery_dataframes_bigframes": 12,
    "07_notebooks_lakehouse_and_graph_bridges": 60,
    "08_mlops_governance_and_safety_gates": 34,
    "09_agentic_bigquery_mcp_and_capstone": 61,
}

BQ_DOC_URL_RE = re.compile(
    r"https://docs\.cloud\.google\.com/bigquery/docs/[^\s\)\]#\"'<>`,;\|]+"
)
PROSE_URL_TALLY_RE = re.compile(
    r"(?:"
    r"\b\d+\s*/\s*\d+[`*]*(?:\s+[\w.`*,\-&]+){0,8}\s+(?:URLs?|Documentation\s+Index)\b"
    r"|\(\s*`?\d+`?\s+(?:Canonical\s+|Spark\s+ML\s+)?URLs?(?:\s+total)?\s*\)"
    r"|`?\b\d+`?-URL\b(?!`?\s*(?i:Limit|Cap|Scanning)\b)"
    r"|\ball\s+[*`]*\d+[*`]*\s+(?:official|legacy)\b[^\n|]{0,120}?\bURLs?\b"
    r"|\b\d+[*`]*\s+official\s+URLs?\b"
    r")"
)
FIRST_TABLE_RE = re.compile(r"<table\b[^>]*>.*?</table>", re.DOTALL | re.IGNORECASE)
FLOATING_TABLE_RE = re.compile(r"<table\b[^>]*\balign\s*=", re.IGNORECASE)
TABLE_HREF_RE = re.compile(r'<a\b[^>]*?\bhref=["\']([^"\']+)["\']', re.IGNORECASE)


def _norm_url(url: str) -> str:
    return url.rstrip(".,;:").rstrip("/")


def _cell_src(cell: dict[str, Any]) -> str:
    src = cell.get("source", "")
    return "".join(src) if isinstance(src, list) else str(src)


def test_manifest_381_urls_zero_overlap_and_module_buckets() -> None:
    manifest_path = WORKSHOP_ROOT / "data" / "bq_ai_docs_urls.json"
    assert manifest_path.is_file()
    raw = manifest_path.read_text(encoding="utf-8")
    assert ("Notebook" + "LM").lower() not in raw.lower()

    data = json.loads(raw)
    assert data["http_verified"] is True
    assert data["total_unique_urls"] == 381
    assert data["counts"] == {
        "p1_core_ai_ml": 291,
        "p2_to_p6_cross_partition": 65,
        "mcp_migration_and_datatransfer_tools": 25,
    }

    urls = data["urls"]
    assert len(urls) == 381
    assert len(set(urls)) == 381
    assert all(u.startswith("https://docs.cloud.google.com/bigquery/docs/") for u in urls)

    sg = data["source_groups"]
    p1 = set(sg["p1_core_ai_ml"])
    p26 = set(sg["p2_to_p6_cross_partition"])
    mcp = set(sg["mcp_migration_and_datatransfer_tools"])
    assert len(p1) == 291 and len(p26) == 65 and len(mcp) == 25
    assert not (p1 & p26) and not (p1 & mcp) and not (p26 & mcp)
    assert (p1 | p26 | mcp) == set(urls)

    mg = data["module_groups"]
    assert set(mg.keys()) == set(EXPECTED_MODULE_BUCKETS.keys())
    union_mod: set[str] = set()
    for mod, expected_n in EXPECTED_MODULE_BUCKETS.items():
        assert len(mg[mod]) == expected_n
        union_mod.update(mg[mod])
    assert union_mod == set(urls)


def test_34_reference_hubs_instructor_guide_root_readme_and_381_url_index() -> None:
    hub_files: list[Path] = []
    for hub, filenames in EXPECTED_HUB_FILES.items():
        for fname in filenames:
            p = WORKSHOP_ROOT / hub / fname
            assert p.is_file(), f"Missing hub file: {hub}/{fname}"
            assert p.read_text(encoding="utf-8").strip()
            hub_files.append(p)
    assert len(hub_files) == 34

    guide = WORKSHOP_ROOT / "INSTRUCTOR_GUIDE.md"
    assert guide.is_file()
    guide_text = guide.read_text(encoding="utf-8")
    assert "europe-west2" in guide_text and "europe-west6" in guide_text
    assert "8091" in guide_text

    root_readme = WORKSHOP_ROOT / "README.md"
    assert root_readme.is_file()
    root_text = root_readme.read_text(encoding="utf-8")
    assert "## 💡 Why This Matters" in root_text
    assert "8091" in root_text
    assert "Copyright 2026 Eri Santos" in root_text

    # 381/381 coverage in references/README.md
    manifest = json.loads(
        (WORKSHOP_ROOT / "data" / "bq_ai_docs_urls.json").read_text(encoding="utf-8")
    )
    expected_urls = {_norm_url(u) for u in manifest["urls"]}
    ref_text = (WORKSHOP_ROOT / "references" / "README.md").read_text(encoding="utf-8")
    found_ref_urls = {_norm_url(u) for u in BQ_DOC_URL_RE.findall(ref_text)}
    missing = sorted(expected_urls - found_ref_urls)
    assert not missing, f"references/README.md missing {len(missing)} URLs: {missing[:5]}"

    # Zero prose URL count tallies and zero personal project / Google LLC leaks across all hubs & root docs
    personal_proj_re = re.compile(r"\b" + r"eri-" + r"bq-" + r"work\b", re.IGNORECASE)
    google_llc_re = re.compile(r"Copyright\s+20\d{2}\s+" + r"Google\s+LLC", re.IGNORECASE)
    for md_path in [*hub_files, guide, root_readme]:
        txt = md_path.read_text(encoding="utf-8")
        rel = md_path.relative_to(WORKSHOP_ROOT).as_posix()
        assert not PROSE_URL_TALLY_RE.search(txt), f"Prose URL tally in {rel}"
        assert not personal_proj_re.search(txt), f"Personal project ID in {rel}"
        assert not google_llc_re.search(txt), f"Non-personal copyright in {rel}"
        assert ("Notebook" + "LM").lower() not in txt.lower(), f"Prohibited tool mention in {rel}"


def test_infra_terraform_security_and_org_policy_invariants() -> None:
    infra_dir = WORKSHOP_ROOT / "infra"
    expected_files = (
        "README.md",
        "versions.tf",
        "variables.tf",
        "main.tf",
        "outputs.tf",
        "terraform.tfvars.example",
        "bootstrap_bigquery_ai.py",
        "teardown_bigquery_ai.py",
    )
    for fname in expected_files:
        assert (infra_dir / fname).is_file(), f"Missing infra/{fname}"

    versions_tf = (infra_dir / "versions.tf").read_text(encoding="utf-8")
    variables_tf = (infra_dir / "variables.tf").read_text(encoding="utf-8")
    main_tf = (infra_dir / "main.tf").read_text(encoding="utf-8")
    all_tf = "\n".join((versions_tf, variables_tf, main_tf))

    # Both google and google-beta must set user_project_override = true & billing_project
    assert all_tf.count("user_project_override") >= 2
    assert all_tf.count("billing_project") >= 2
    assert "uniform_bucket_level_access = true" in main_tf
    assert 'public_access_prevention    = "enforced"' in main_tf or 'public_access_prevention = "enforced"' in main_tf
    assert "disable_on_destroy" in main_tf
    assert "disable_dependent_services" in main_tf
    assert "google_service_account_key" not in all_tf
    assert "bq-ai-workshop-dlp-deid" in all_tf
    assert "enable_spark_network" in variables_tf
    assert re.search(
        r'variable\s+"enable_spark_network"\s*\{[^}]*default\s*=\s*false',
        variables_tf,
        re.DOTALL,
    )


def test_pyproject_gitignore_env_example_and_retired_legacy_removal() -> None:
    pyproject = tomllib.loads((WORKSHOP_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["tool"]["hatch"]["build"]["targets"]["wheel"]["packages"] == ["bq_ai_lab"]
    deps = pyproject["project"]["dependencies"]
    assert any("google-adk[bigquery-analytics,gcp,mcp]==2.15.0" in d for d in deps)
    assert not any(d.lower().startswith(("torch", "pyspark")) for d in deps)

    gitignore = (WORKSHOP_ROOT / ".gitignore").read_text(encoding="utf-8")
    for pattern in (".env", "uv.lock", ".bq_ai_lab_state.json"):
        assert pattern in gitignore, f".gitignore missing {pattern}"

    env_example = (WORKSHOP_ROOT / ".env.example").read_text(encoding="utf-8")
    assert ("eri-" + "bq-" + "work") not in env_example.lower()
    assert "8091" in env_example
    assert "104857600" in env_example
    assert "gemini-3.8-flash" in env_example

    retired_paths = (
        "00_setup_workshop_environment.ipynb",
        "01-generative-ai-and-managed-sql-functions",
        "02-vector-search-embeddings-and-rag",
        "03-bigquery-ml-tabular-and-explainability",
        "04-time-series-forecasting-and-anomalies",
        "05-bigquery-dataframes-bigframes-python",
        "06-notebooks-biglake-and-spark-procedures",
        "07-mlops-feature-serving-monitoring-and-orchestration",
        "data/" + "p1_" + "notebook" + "lm_urls.json",
        "data/verify_all_lessons.py",
        "data/setup_workshop_data.py",
        "data/synthetic",
    )
    for rel in retired_paths:
        assert not (WORKSHOP_ROOT / rel).exists(), f"Retired path must not exist: {rel}"


def test_compass_notebook_five_badge_and_colab_enterprise_guard() -> None:
    nb_path = WORKSHOP_ROOT / "00_setup_and_bigquery_ai_compass.ipynb"
    assert nb_path.is_file()
    raw = nb_path.read_text(encoding="utf-8")
    assert ("eri-" + "bq-" + "work") not in raw.lower()
    assert ("Notebook" + "LM").lower() not in raw.lower()

    nb = json.loads(raw)
    assert nb["nbformat"] == 4
    cells = nb["cells"]
    assert len(cells) >= 4

    c0 = cells[0]
    assert c0["cell_type"] == "code"
    assert "license" in c0["metadata"].get("tags", [])
    assert c0["metadata"].get("cellView") == "form"
    assert c0["outputs"] == []
    assert c0["execution_count"] is None
    assert "Copyright 2026 Eri Santos" in _cell_src(c0)

    c1 = cells[1]
    assert c1["cell_type"] == "markdown"
    c1_text = _cell_src(c1)
    assert not FLOATING_TABLE_RE.search(c1_text)
    t_match = FIRST_TABLE_RE.search(c1_text)
    assert t_match is not None
    assert len(TABLE_HREF_RE.findall(t_match.group(0))) == 5
    assert "**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)" in c1_text

    c2 = cells[2]
    assert c2["cell_type"] == "code"
    assert "setup" in c2["metadata"].get("tags", [])
    assert "COLAB_ENTERPRISE" in _cell_src(c2)


EXPECTED_CURRICULUM: dict[str, tuple[str, ...]] = {
    "01_generative_ai_and_managed_sql": (
        "01.1_connections_remote_models_and_model_routing",
        "01.2_ai_generate_and_structured_outputs",
        "01.3_managed_ai_operators_and_pipe_syntax",
        "01.4_token_budgeting_distillation_and_ai_finops",
    ),
    "02_unstructured_and_multimodal_processing": (
        "02.1_object_tables_and_objectref_multimodal_tables",
        "02.2_document_intelligence_parse_and_chunk",
        "02.3_multimodal_gemini_and_image_sql_transforms",
        "02.4_cloud_ai_services_python_udfs_and_remote_fns",
    ),
    "03_embeddings_vector_search_and_rag": (
        "03.1_text_multimodal_and_open_embeddings",
        "03.2_autonomous_embeddings_and_ai_indexes",
        "03.3_vector_indexes_and_lexical_search_indexes",
        "03.4_vector_search_hybrid_ai_search_and_ai_rank",
        "03.5_end_to_end_multimodal_pdf_rag_pipeline",
    ),
    "04_bigquery_ml_and_foundation_models": (
        "04.1_bqml_foundations_and_transform_pipelines",
        "04.2_tree_ensembles_dnn_automl_and_hpt",
        "04.3_zero_shot_tabfm_and_supervised_benchmarks",
        "04.4_xai_key_drivers_contribution_and_causal_effect",
        "04.5_unsupervised_recsys_and_model_import",
    ),
    "05_time_series_forecasting_and_anomalies": (
        "05.1_timesfm_univariate_and_anomaly_detection",
        "05.2_timesfm_3_multivariate_forecasting",
        "05.3_arima_plus_xreg_and_hierarchical_forecasting",
        "05.4_decomposition_change_points_and_ml_anomalies",
    ),
    "06_bigquery_dataframes_bigframes": (
        "06.1_bigframes_sessions_partial_ordering_and_io",
        "06.2_transformations_bbq_udfs_viz_and_dbt",
        "06.3_bigframes_ml_pipelines_and_registry",
        "06.4_bigframes_ai_multimodal_and_llm_pipelines",
    ),
    "07_notebooks_lakehouse_and_graph_bridges": (
        "07.1_colab_enterprise_data_science_agent_and_apps",
        "07.2_biglake_storage_api_transfers_and_spark_procs",
        "07.3_cross_engine_and_graphrag_bridge",
    ),
    "08_mlops_governance_and_safety_gates": (
        "08.1_point_in_time_features_and_online_serving",
        "08.2_vertex_model_registry_aliases_and_export",
        "08.3_skew_drift_tfdv_and_ai_index_monitoring",
        "08.4_dlp_model_armor_safety_gates_and_ct_orchestration",
    ),
    "09_agentic_bigquery_mcp_and_capstone": (
        "09.1_conversational_analytics_data_agents_and_studio_ai",
        "09.2_managed_bigquery_mcp_agent_skills_and_analytics",
        "09.3_capstone_multimodal_enterprise_intelligence_agent",
    ),
}

REQUIRED_LESSON_BUNDLE: tuple[str, ...] = (
    "README.md",
    "demo.ipynb",
    "demo.sql",
    "demo.py",
    "exercise.sql",
    "exercise.py",
    "solution.sql",
    "solution.py",
)


def test_all_9_modules_36_lessons_37_notebooks_and_381_url_workshop_coverage() -> None:
    """Enforce full 9-module, 36-lesson, 37 five-badge notebook, and 381/381 URL completeness."""
    assert len(EXPECTED_CURRICULUM) == 9
    lesson_dirs: list[Path] = []
    notebooks: list[Path] = [WORKSHOP_ROOT / "00_setup_and_bigquery_ai_compass.ipynb"]
    workshop_md_urls: set[str] = set()

    for mod_name, lessons in EXPECTED_CURRICULUM.items():
        mod_dir = WORKSHOP_ROOT / mod_name
        assert mod_dir.is_dir(), f"Missing module directory: {mod_name}"
        mod_readme = mod_dir / "README.md"
        assert mod_readme.is_file(), f"Missing module README: {mod_name}/README.md"
        mod_txt = mod_readme.read_text(encoding="utf-8")
        assert not PROSE_URL_TALLY_RE.search(mod_txt), f"Prose URL tally in {mod_name}/README.md"
        workshop_md_urls.update(_norm_url(u) for u in BQ_DOC_URL_RE.findall(mod_txt))

        for lesson_name in lessons:
            ldir = mod_dir / lesson_name
            assert ldir.is_dir(), f"Missing lesson directory: {mod_name}/{lesson_name}"
            lesson_dirs.append(ldir)
            for fname in REQUIRED_LESSON_BUNDLE:
                assert (ldir / fname).is_file(), f"Missing {mod_name}/{lesson_name}/{fname}"

            readme_txt = (ldir / "README.md").read_text(encoding="utf-8")
            lines = readme_txt.splitlines()
            assert len(lines) >= 150, f"{lesson_name}/README.md has {len(lines)} lines (< 150)"
            assert "## 🧠 Intuition First" in readme_txt, f"{lesson_name}/README.md missing Intuition First"
            assert not PROSE_URL_TALLY_RE.search(readme_txt), f"Prose URL tally in {lesson_name}/README.md"
            workshop_md_urls.update(_norm_url(u) for u in BQ_DOC_URL_RE.findall(readme_txt))
            notebooks.append(ldir / "demo.ipynb")

    assert len(lesson_dirs) == 36
    assert len(notebooks) == 37
    assert (
        WORKSHOP_ROOT
        / "09_agentic_bigquery_mcp_and_capstone"
        / "09.3_capstone_multimodal_enterprise_intelligence_agent"
        / "grade.py"
    ).is_file()

    # Include hub Markdown files (excluding references/README.md) alongside modules/lessons
    for hub, fnames in EXPECTED_HUB_FILES.items():
        if hub == "references":
            continue
        for fname in fnames:
            hub_txt = (WORKSHOP_ROOT / hub / fname).read_text(encoding="utf-8")
            workshop_md_urls.update(_norm_url(u) for u in BQ_DOC_URL_RE.findall(hub_txt))

    manifest = json.loads(
        (WORKSHOP_ROOT / "data" / "bq_ai_docs_urls.json").read_text(encoding="utf-8")
    )
    expected_urls = {_norm_url(u) for u in manifest["urls"]}
    ref_urls = {
        _norm_url(u)
        for u in BQ_DOC_URL_RE.findall(
            (WORKSHOP_ROOT / "references" / "README.md").read_text(encoding="utf-8")
        )
    }
    assert not (expected_urls - ref_urls), (
        f"references/README.md missing {len(expected_urls - ref_urls)} manifest URLs"
    )
    missing_workshop = sorted(expected_urls - workshop_md_urls)
    assert not missing_workshop, (
        f"Workshop .md files (excl. references/README.md) missing "
        f"{len(missing_workshop)} manifest URLs: {missing_workshop[:5]}"
    )

    for nb_path in notebooks:
        nb = json.loads(nb_path.read_text(encoding="utf-8"))
        assert nb.get("nbformat") == 4, f"{nb_path}: expected nbformat 4"
        cells = nb.get("cells", [])
        assert len(cells) >= 4, f"{nb_path}: expected >= 4 cells"
        c0 = cells[0]
        assert "license" in c0.get("metadata", {}).get("tags", []), f"{nb_path}: Cell 0 missing license tag"
        assert c0.get("outputs") == [] and c0.get("execution_count") is None, f"{nb_path}: Cell 0 must be clean"
        c1_text = _cell_src(cells[1])
        t_match = FIRST_TABLE_RE.search(c1_text)
        assert t_match is not None and len(TABLE_HREF_RE.findall(t_match.group(0))) == 5, (
            f"{nb_path}: expected 5 launch badges in Cell 1"
        )
        assert "setup" in cells[2].get("metadata", {}).get("tags", []), f"{nb_path}: Cell 2 missing setup tag"
