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
"""Offline contract tests for Apache Beam YAML and streaming config artifacts (`05.2` & `08.2`).

Runs strictly offline with zero silent skips. Negative-guard search needles are concatenated
dynamically so static repository scanners produce zero self-triggers on this module.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

WORKSHOP_ROOT: Path = Path(__file__).resolve().parent.parent

LESSON_05_2_DIR: Path = (
    WORKSHOP_ROOT
    / "05_multi_engine_processing_streaming_and_serving"
    / "05.2_pubsub_iceberg_kafka_connect_dataflow_yaml_and_cdc"
)
LESSON_08_2_DIR: Path = (
    WORKSHOP_ROOT
    / "08_lakehouse_migration_and_zero_downtime_cutover"
    / "08.2_dataflow_iceberg_delta_cdc_beam_yaml_and_register_table"
)

BEAM_05_2_YAML: Path = LESSON_05_2_DIR / "beam_pipeline.yaml"
PUBSUB_05_2_YAML: Path = LESSON_05_2_DIR / "pubsub_smt_config.yaml"
PUBSUB_05_2_JS: Path = LESSON_05_2_DIR / "pubsub_smt_enrich.js"
BEAM_08_2_YAML: Path = LESSON_08_2_DIR / "beam_pipeline.yaml"

EXPECTED_REGIONAL_REST_URI: str = (
    "https://biglake.us-central1.rep.googleapis.com/iceberg/v1/restcatalog"
)
EXPECTED_AUTH_MANAGER: str = "org.apache.iceberg.gcp.auth.GoogleAuthManager"
ALLOWED_BEAM_TOP_KEYS: frozenset[str] = frozenset({"options", "pipeline", "providers"})
MAX_JS_UDF_BYTES: int = 20 * 1024

# Dynamically concatenated negative-guard needles (zero literal self-triggers)
_BANNED_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("excluded_omni", re.compile(re.escape("BigQuery " + "Omni"), re.IGNORECASE)),
    ("excluded_df", re.compile(re.escape("Cloud Data " + "Fusion"), re.IGNORECASE)),
    ("excluded_cdap", re.compile(r"\b" + "CD" + "AP" + r"\b", re.IGNORECASE)),
    (
        "non_personal_copyright",
        re.compile(r"Copyright\s+20\d{2}\s+" + "Google" + r"\s+" + "LLC", re.IGNORECASE),
    ),
    ("reserved_probe", re.compile(r"/" + "health" + r"z\b", re.IGNORECASE)),
    ("nlm_mention", re.compile(re.escape("Note" + "bookLM"), re.IGNORECASE)),
    ("retired_1_0", re.compile(re.escape("gemini-" + "1.0-"), re.IGNORECASE)),
    ("retired_1_5", re.compile(re.escape("gemini-" + "1.5-"), re.IGNORECASE)),
    ("retired_2_0", re.compile(re.escape("gemini-" + "2.0-"), re.IGNORECASE)),
    ("retired_2_5", re.compile(re.escape("gemini-" + "2.5-"), re.IGNORECASE)),
    ("retired_3_6", re.compile(re.escape("gemini-" + "3.6-"), re.IGNORECASE)),
    ("retired_live_2_5", re.compile(re.escape("gemini-live-" + "2.5-"), re.IGNORECASE)),
    ("retired_disp_2_5", re.compile(r"\b" + re.escape("Gemini " + "2.5") + r"\b", re.IGNORECASE)),
    ("corp_email", re.compile(re.escape("@" + "google" + ".com"), re.IGNORECASE)),
    ("project_number", re.compile(r"\bprojects/\d{12}(?:/|\b)")),
    ("static_aws_key", re.compile(r"\bAK" + r"IA[0-9A-Z]{16}\b")),
)


def _load_yaml(path: Path) -> dict[str, Any]:
    assert path.is_file(), f"Required artifact missing: {path}"
    parsed = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(parsed, dict), f"{path.name}: top-level YAML document must be a mapping"
    return parsed


def _iter_input_refs(raw_input: Any) -> list[str]:
    if raw_input is None:
        return []
    if isinstance(raw_input, str):
        return [raw_input]
    if isinstance(raw_input, list):
        return [str(item) for item in raw_input]
    if isinstance(raw_input, dict):
        return [str(val) for val in raw_input.values()]
    raise AssertionError(f"Unsupported Beam YAML input reference type: {type(raw_input).__name__}")


def _assert_valid_beam_dag(doc: dict[str, Any], label: str) -> dict[str, dict[str, Any]]:
    extra_keys = set(doc.keys()) - ALLOWED_BEAM_TOP_KEYS
    assert not extra_keys, f"{label}: unexpected top-level Beam YAML keys: {sorted(extra_keys)}"
    pipeline = doc.get("pipeline")
    assert isinstance(pipeline, dict), f"{label}: missing `pipeline` mapping"
    transforms = pipeline.get("transforms")
    assert isinstance(transforms, list) and len(transforms) >= 2, (
        f"{label}: `pipeline.transforms` must declare at least 2 transforms"
    )

    by_name: dict[str, dict[str, Any]] = {}
    error_outputs: dict[str, set[str]] = {}
    for idx, step in enumerate(transforms):
        assert isinstance(step, dict), f"{label}: transform #{idx} must be a mapping"
        name = step.get("name")
        ttype = step.get("type")
        assert isinstance(name, str) and name.strip(), f"{label}: transform #{idx} missing name"
        assert isinstance(ttype, str) and ttype.strip(), f"{label}: transform {name!r} missing type"
        assert name not in by_name, f"{label}: duplicate transform name {name!r}"
        by_name[name] = step

        err_cfg = (step.get("config") or {}).get("error_handling")
        if isinstance(err_cfg, dict) and err_cfg.get("output"):
            error_outputs.setdefault(name, set()).add(str(err_cfg["output"]))

    # Validate every input reference (including Beam YAML `Transform.output_tag` syntax)
    deps: dict[str, list[str]] = {name: [] for name in by_name}
    for name, step in by_name.items():
        for ref in _iter_input_refs(step.get("input")):
            if "." in ref:
                upstream, tag = ref.split(".", 1)
                assert upstream in by_name, (
                    f"{label}: transform {name!r} references unknown upstream {upstream!r}"
                )
                assert tag in error_outputs.get(upstream, set()), (
                    f"{label}: transform {name!r} references undeclared output tag {ref!r}"
                )
            else:
                upstream = ref
                assert upstream in by_name, (
                    f"{label}: transform {name!r} references unknown upstream {upstream!r}"
                )
            assert upstream != name, f"{label}: transform {name!r} cannot reference itself"
            deps[name].append(upstream)

    # Confirm acyclicity via 3-color DFS
    state: dict[str, int] = {name: 0 for name in by_name}

    def _visit(node: str) -> None:
        state[node] = 1
        for parent in deps[node]:
            if state[parent] == 1:
                raise AssertionError(f"{label}: cycle detected involving {node!r} -> {parent!r}")
            if state[parent] == 0:
                _visit(parent)
        state[node] = 2

    for node in by_name:
        if state[node] == 0:
            _visit(node)

    sources = [n for n, parents in deps.items() if not parents]
    assert sources, f"{label}: DAG must declare at least one root source transform"
    referenced = {p for parents in deps.values() for p in parents}
    sinks = [n for n in by_name if n not in referenced]
    assert sinks, f"{label}: DAG must declare at least one terminal sink transform"
    return by_name


def _assert_lakehouse_catalog_props(cprops: dict[str, Any], label: str) -> None:
    assert cprops.get("type") == "rest", f"{label}: catalog type must be 'rest'"
    assert cprops.get("uri") == EXPECTED_REGIONAL_REST_URI, (
        f"{label}: must target regional us-central1 endpoint {EXPECTED_REGIONAL_REST_URI}"
    )
    warehouse = str(cprops.get("warehouse", ""))
    assert warehouse.startswith("gs://"), f"{label}: warehouse must be a gs:// URI"
    assert cprops.get("header.x-goog-user-project") == "${PROJECT_ID}", (
        f"{label}: must pass caller billing header header.x-goog-user-project"
    )
    assert cprops.get("header.X-Iceberg-Access-Delegation") == "vended-credentials", (
        f"{label}: must enable credential vending delegation header"
    )
    assert cprops.get("rest.auth.type") == EXPECTED_AUTH_MANAGER, (
        f"{label}: must use {EXPECTED_AUTH_MANAGER} for automatic token refresh"
    )
    assert "header.Authorization" not in cprops, (
        f"{label}: static Authorization Bearer token header expires after 1 hour and is prohibited"
    )
    assert cprops.get("rest-metrics-reporting-enabled") == "false"
    assert cprops.get("io-impl") == "org.apache.iceberg.gcp.gcs.GCSFileIO"


def _assert_no_static_bearer_values(node: Any, label: str) -> None:
    if isinstance(node, dict):
        for k, v in node.items():
            assert str(k).lower() != "header.authorization", (
                f"{label}: static header.Authorization prohibited"
            )
            _assert_no_static_bearer_values(v, label)
    elif isinstance(node, list):
        for item in node:
            _assert_no_static_bearer_values(item, label)
    elif isinstance(node, str):
        assert not re.search(r"\bBearer\s+[A-Za-z0-9._-]{8,}", node), (
            f"{label}: literal static Bearer token detected in config value"
        )


def test_beam_05_2_streaming_kafka_to_iceberg_contract() -> None:
    """Validate `05.2/beam_pipeline.yaml` streaming DAG, OAUTHBEARER, and Break-It #9b tuning."""
    doc = _load_yaml(BEAM_05_2_YAML)
    options = doc.get("options", {})
    assert options.get("streaming") is True
    assert options.get("region") == "us-central1"
    assert options.get("enable_streaming_engine") is True

    by_name = _assert_valid_beam_dag(doc, "05.2/beam_pipeline.yaml")
    by_type = {step["type"]: step for step in by_name.values()}
    assert {"ReadFromKafka", "Filter", "MapToFields", "WriteToIceberg"} <= set(by_type)

    # Kafka source auth & embedded JSON Schema validation
    kafka_cfg = by_type["ReadFromKafka"]["config"]
    assert kafka_cfg.get("format") == "JSON"
    schema_obj = json.loads(kafka_cfg["schema"])
    assert schema_obj.get("type") == "object"
    assert {"id", "customer_id", "region", "amount_usd", "event_ts"} <= set(
        schema_obj.get("required", [])
    )
    consumer_cfg = kafka_cfg["consumer_config"]
    assert consumer_cfg.get("security.protocol") == "SASL_SSL"
    assert consumer_cfg.get("sasl.mechanism") == "OAUTHBEARER"
    assert "GcpLoginCallbackHandler" in consumer_cfg.get("sasl.login.callback.handler.class", "")

    # Iceberg sink Break-It #9b anti-small-file tuning + regional REST catalog props
    sink_cfg = by_type["WriteToIceberg"]["config"]
    assert sink_cfg.get("mode") == "append"
    assert sink_cfg.get("distribution_mode") == "hash"
    assert sink_cfg.get("autosharding") is False
    assert "bucket(id, 64)" in sink_cfg.get("partition_fields", [])
    assert int(sink_cfg.get("triggering_frequency_seconds", 0)) >= 1
    _assert_lakehouse_catalog_props(sink_cfg["catalog_properties"], "05.2/WriteToIceberg")

    tprops = sink_cfg.get("table_properties", {})
    assert tprops.get("format-version") in {"2", "3"}
    assert tprops.get("write.format.default") == "parquet"
    assert tprops.get("write.parquet.compression-codec") in {"zstd", "snappy"}
    _assert_no_static_bearer_values(doc, "05.2/beam_pipeline.yaml")


def test_pubsub_05_2_smt_config_contract() -> None:
    """Validate companion `05.2/pubsub_smt_config.yaml` and JS UDF size/limit invariants."""
    doc = _load_yaml(PUBSUB_05_2_YAML)
    sub = doc["subscription"]
    assert "iceberg_config" not in sub, "Pub/Sub exposes bigquery_config, not iceberg_config"

    bq_cfg = sub["bigquery_config"]
    assert bool(bq_cfg.get("use_topic_schema")) ^ bool(bq_cfg.get("use_table_schema")), (
        "use_topic_schema and use_table_schema are mutually exclusive"
    )

    smts = sub.get("message_transforms", [])
    assert 1 <= len(smts) <= 5, "Pub/Sub caps SMTs at 5 per topic or subscription"
    ai_smts = [s["ai_inference"] for s in smts if "ai_inference" in s]
    assert len(ai_smts) <= 1, "Pub/Sub allows at most 1 AI Inference SMT per subscription"
    from lakehouse_lab.config import GLOBAL_ENDPOINT_MODELS

    for ai_cfg in ai_smts:
        assert int(ai_cfg["timeout_seconds"]) <= 60
        assert ai_cfg["endpoint_region"] == sub["export_region"] == "us-central1"
        endpoint = str(ai_cfg["endpoint"])
        assert "/locations/us-central1/endpoints/" in endpoint
        for global_model in GLOBAL_ENDPOINT_MODELS:
            assert f"/locations/us-central1/publishers/google/models/{global_model}" not in endpoint
        assert ai_cfg.get("canonical_model_reference") == "gemini-3.8-flash"
        assert ai_cfg.get("canonical_model_location") == "global"

    js_smts = [s["javascript_udf"] for s in smts if "javascript_udf" in s]
    assert js_smts
    for js_cfg in js_smts:
        assert int(js_cfg["max_execution_ms"]) <= 500
    assert PUBSUB_05_2_JS.is_file()
    assert PUBSUB_05_2_JS.stat().st_size <= MAX_JS_UDF_BYTES

    gcs_contrast = doc["gcs_subscription_contrast"]
    assert gcs_contrast.get("supports_parquet_directly") is False
    assert set(gcs_contrast.get("supported_formats", [])) == {"text", "avro"}


def test_beam_08_2_batch_parquet_import_and_staging_contract() -> None:
    """Validate `08.2/beam_pipeline.yaml` in-place `IcebergAddFiles` and `CopyFilesToGCS` DAG."""
    doc = _load_yaml(BEAM_08_2_YAML)
    options = doc.get("options", {})
    assert options.get("streaming") is False, "IcebergAddFiles supports batch pipelines only"
    assert options.get("region") == "us-central1"
    assert options.get("use_public_ips") is False

    by_name = _assert_valid_beam_dag(doc, "08.2/beam_pipeline.yaml")
    by_type: dict[str, list[dict[str, Any]]] = {}
    for step in by_name.values():
        by_type.setdefault(step["type"], []).append(step)

    assert len(by_type.get("CreateGlobalInput", [])) == 2
    assert len(by_type.get("IcebergAddFiles", [])) == 2
    assert len(by_type.get("CopyFilesToGCS", [])) == 1
    assert len(by_type.get("WriteToJson", [])) == 2

    # All CreateGlobalInput stages must reshuffle Parquet globs for parallel footer scans
    all_elements: list[str] = []
    for src in by_type["CreateGlobalInput"]:
        cfg = src["config"]
        assert cfg.get("reshuffle") is True
        elems = cfg.get("elements", [])
        assert elems and all(str(e).endswith(".parquet") for e in elems)
        all_elements.extend(str(e) for e in elems)
    assert any(e.startswith("gs://") for e in all_elements), "Missing GCS in-place Parquet glob"
    assert any(e.startswith("s3://") for e in all_elements), "Missing S3 staged Parquet glob"

    # Branch A registers GCS Parquet directly in place (no CopyFilesToGCS hop)
    in_place_step = by_name["RegisterGcsParquetInPlace"]
    assert by_name[in_place_step["input"]]["type"] == "CreateGlobalInput"

    # Branch B stages S3 -> us-central1 GCS via CopyFilesToGCS with Secret Manager credentials
    copy_step = by_type["CopyFilesToGCS"][0]
    copy_cfg = copy_step["config"]
    assert str(copy_cfg.get("gcs_file_path", "")).startswith("gs://")
    src_opts = copy_cfg.get("source_options", {})
    assert src_opts.get("provider") in {"S3Options", "AzureOptions"}
    secret_ref = str(src_opts.get("credentials_secret", ""))
    assert "/locations/us-central1/secrets/" in secret_ref
    staged_step = by_name["RegisterStagedParquetInIceberg"]
    assert staged_step["input"] == copy_step["name"]

    # Every IcebergAddFiles stage enforces regional endpoint, GoogleAuthManager & error handling
    for add_step in by_type["IcebergAddFiles"]:
        cfg = add_step["config"]
        assert cfg.get("catalog_name") == "lakehouse_catalog"
        assert str(cfg.get("table", "")).startswith("medallion.")
        _assert_lakehouse_catalog_props(cfg["catalog_properties"], f"08.2/{add_step['name']}")
        assert cfg.get("error_handling", {}).get("output") == "failed_files"

    # Confirm error sinks route to gs:// JSON logs
    for err_sink in by_type["WriteToJson"]:
        path_val = str(err_sink["config"].get("path", ""))
        assert path_val.startswith("gs://") and path_val.endswith(".json")
    _assert_no_static_bearer_values(doc, "08.2/beam_pipeline.yaml")


def test_08_2_demo_loader_stays_in_sync_with_beam_yaml() -> None:
    """Confirm `08.2/demo.py:load_and_verify_beam_yaml()` validates `08.2/beam_pipeline.yaml`."""
    demo_path = LESSON_08_2_DIR / "demo.py"
    assert demo_path.is_file()
    spec = importlib.util.spec_from_file_location("lesson_08_2_demo_under_test", demo_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    try:
        spec.loader.exec_module(mod)
        summary = mod.load_and_verify_beam_yaml(BEAM_08_2_YAML)
    finally:
        sys.modules.pop(spec.name, None)

    assert summary["streaming"] is False
    assert summary["region"] == "us-central1"
    assert summary["transform_count"] == 7
    assert {"CopyFilesToGCS", "CreateGlobalInput", "IcebergAddFiles", "WriteToJson"} == set(
        summary["transform_types"]
    )


@pytest.mark.parametrize(
    "artifact_path",
    [BEAM_05_2_YAML, PUBSUB_05_2_YAML, BEAM_08_2_YAML],
    ids=["05_2_beam", "05_2_pubsub_smt", "08_2_beam"],
)
def test_yaml_artifacts_copyright_and_hygiene(artifact_path: Path) -> None:
    """Verify Apache-2.0 personal copyright and zero banned strings across all YAML artifacts."""
    assert artifact_path.is_file()
    raw = artifact_path.read_text(encoding="utf-8")
    first_lines = "\n".join(raw.splitlines()[:5])
    assert "Copyright 2026 Eri Santos" in first_lines
    assert "SPDX-License-Identifier: Apache-2.0" in first_lines
    for label, pattern in _BANNED_PATTERNS:
        assert not pattern.search(raw), f"{artifact_path.name}: triggered banned pattern {label}"
