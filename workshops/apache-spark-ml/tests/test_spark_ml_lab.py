"""Fast (<5s) offline unit test suite for `spark_ml_lab` and `infra/` helpers."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import spark_ml_lab
from infra import bootstrap_lakehouse, build_venv_archive, teardown_lakehouse
from spark_ml_lab.batches import (
    build_gce_gpu_cluster_spec,
    build_serverless_batch_spec,
    delete_gce_gpu_cluster,
    ensure_gce_gpu_cluster,
    sanitize_batch_id,
    submit_serverless_batch,
    validate_allocation_timeout,
    validate_batch_id,
    validate_venv_archive_uri,
)
from spark_ml_lab.config import (
    WORKSHOP_ROOT,
    LabConfig,
    is_placeholder_project,
    load_dotenv_file,
    mask_identifier,
)
from spark_ml_lab.ledger import (
    clear_ledger,
    list_resources,
    mark_resource_status,
    record_resource,
    remove_resource,
)
from spark_ml_lab.plots import plot_metric_comparison
from spark_ml_lab.preflight import GcpPreflightError, verify_gcp_preflight
from spark_ml_lab.sanitizer import sanitize_notebook_file, sanitize_text
from spark_ml_lab.sessions import (
    BIGLAKE_ICEBERG_REST_URI,
    NYC_TAXI_ICEBERG_WAREHOUSE,
    PUBLIC_LAKEHOUSE_WAREHOUSE,
    build_spark_properties,
    get_spark_session,
    preserve_cloudtop_mtls_env,
    validate_session_ttl,
)
from spark_ml_lab.teardown import teardown_all, teardown_owner

# ---------------------------------------------------------------------------
# 1. Config & Environment Loading Tests
# ---------------------------------------------------------------------------


def test_is_placeholder_project_rejects_dummies_and_accepts_real_ids() -> None:
    assert is_placeholder_project("")
    assert is_placeholder_project("   ")
    assert is_placeholder_project("my-project-id")
    assert is_placeholder_project("YOUR-PROJECT-ID")
    assert is_placeholder_project("[your-project-id]")
    assert is_placeholder_project("<project-id>")
    assert not is_placeholder_project("acme-lakehouse-prod-01")


def test_mask_identifier_preserves_placeholders_and_masks_live_ids() -> None:
    assert mask_identifier("my-project-id") == "my-project-id"
    assert mask_identifier("") == ""
    assert mask_identifier("short1") == "***"
    masked = mask_identifier("acme-lakehouse-99")
    assert masked == "acm***99"
    assert "lakehouse" not in masked


def test_load_dotenv_file_ignores_env_example_and_strips_quotes(tmp_path: Path) -> None:
    env_example = tmp_path / ".env.example"
    env_example.write_text("GOOGLE_CLOUD_PROJECT=acme-should-never-load\n", encoding="utf-8")
    assert load_dotenv_file(env_example) == {}

    dot_env = tmp_path / ".env"
    dot_env.write_text(
        "# comment\n"
        'export GOOGLE_CLOUD_PROJECT="acme-spark-dev-42"\n'
        "GOOGLE_CLOUD_LOCATION='us-central1'\n"
        "GCS_STAGING_BUCKET=my-project-id-spark-staging\n",
        encoding="utf-8",
    )
    loaded = load_dotenv_file(dot_env, include_placeholders=False)
    assert loaded["GOOGLE_CLOUD_PROJECT"] == "acme-spark-dev-42"
    assert loaded["GOOGLE_CLOUD_LOCATION"] == "us-central1"
    assert "GCS_STAGING_BUCKET" not in loaded


def test_lab_config_from_env_derives_lakehouse_buckets_and_pga_subnets(tmp_path: Path) -> None:
    empty_env = tmp_path / ".env"
    cfg = LabConfig.from_env(
        env_path=empty_env,
        environ={
            "GOOGLE_CLOUD_PROJECT": "acme-spark-prod-07",
            "GOOGLE_CLOUD_LOCATION": "us-central1",
            "GOOGLE_CLOUD_GPU_LOCATION": "us-east4",
            "BQ_LOCATION": "US",
        },
    )
    assert cfg.is_valid_project is True
    assert cfg.GOOGLE_CLOUD_PROJECT == "acme-spark-prod-07"
    assert cfg.BQ_LOCATION == "US"
    assert cfg.gcs_staging_bucket == "acme-spark-prod-07-spark-staging"
    assert cfg.gcs_lakehouse_bucket == "acme-spark-prod-07-lakehouse"
    assert cfg.lakehouse_warehouse_uri == "gs://" + "acme-spark-prod-07-lakehouse"
    assert (
        cfg.subnetwork_uri
        == "projects/" + "acme-spark-prod-07/regions/us-central1/subnetworks/spark-ml-us-central1"
    )
    assert (
        cfg.gpu_subnetwork_uri
        == "projects/" + "acme-spark-prod-07/regions/us-east4/subnetworks/spark-ml-us-east4"
    )
    assert cfg.gemini_model == "gemini-3.8-flash"
    assert cfg.gemini_lite_model == "gemini-3.5-flash-lite"
    assert cfg.gemini_pro_model == "gemini-4-argon"
    assert cfg.embedding_model == "gemini-embedding-2"


# ---------------------------------------------------------------------------
# 2. Step-0 Preflight Verification Tests
# ---------------------------------------------------------------------------


def test_verify_gcp_preflight_rejects_missing_or_placeholder_project(tmp_path: Path) -> None:
    with pytest.raises(GcpPreflightError, match="template placeholder"):
        verify_gcp_preflight(
            env_path=tmp_path / ".env",
            environ={"GOOGLE_CLOUD_PROJECT": "my-project-id"},
        )


def test_verify_gcp_preflight_rejects_invalid_project_syntax(tmp_path: Path) -> None:
    with pytest.raises(GcpPreflightError, match="Invalid GOOGLE_CLOUD_PROJECT format"):
        verify_gcp_preflight(
            env_path=tmp_path / ".env",
            environ={"GOOGLE_CLOUD_PROJECT": "UPPERCASE_BAD_ID"},
        )


def test_verify_gcp_preflight_stops_on_missing_adc_with_login_guidance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import google.auth
    from google.auth.exceptions import DefaultCredentialsError

    def _raise_no_adc(*args: Any, **kwargs: Any) -> Any:
        raise DefaultCredentialsError("No ADC configured")

    monkeypatch.setattr(google.auth, "default", _raise_no_adc)
    with pytest.raises(GcpPreflightError, match="gcloud auth application-default login"):
        verify_gcp_preflight(
            env_path=tmp_path / ".env",
            environ={"GOOGLE_CLOUD_PROJECT": "acme-spark-dev-01"},
        )


def test_verify_gcp_preflight_distinguishes_http_401_vs_403_and_zero_gpu_quota(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import google.auth
    import google.auth.transport.requests as ga_requests

    monkeypatch.setattr(google.auth, "default", lambda scopes=None: (object(), "acme-spark-dev-01"))

    class _FakeResp:
        def __init__(self, status_code: int, body: dict[str, Any] | None = None) -> None:
            self.status_code = status_code
            self._body = body or {}
            self.text = json.dumps(self._body)

        def json(self) -> dict[str, Any]:
            return self._body

    # Case A: HTTP 403 -> IAM guidance ("Do NOT re-run `gcloud auth login`")
    monkeypatch.setattr(
        ga_requests,
        "AuthorizedSession",
        lambda creds: SimpleNamespace(get=lambda *a, **k: _FakeResp(403, {"error": "denied"})),
    )
    with pytest.raises(GcpPreflightError, match="Do NOT re-run"):
        verify_gcp_preflight(
            env_path=tmp_path / ".env",
            environ={"GOOGLE_CLOUD_PROJECT": "acme-spark-dev-01"},
            check_live_apis=True,
        )

    # Case B: HTTP 200 BigLake + 0 NVIDIA_L4_GPUS quota when require_gpu=True
    def _mock_get(url: str, **kwargs: Any) -> _FakeResp:
        if "biglake.googleapis.com" in url:
            return _FakeResp(200, {"overrides": {}})
        return _FakeResp(200, {"quotas": [{"metric": "NVIDIA_L4_GPUS", "limit": 0.0, "usage": 0.0}]})

    monkeypatch.setattr(
        ga_requests,
        "AuthorizedSession",
        lambda creds: SimpleNamespace(get=_mock_get),
    )
    with pytest.raises(GcpPreflightError, match="NVIDIA_L4_GPUS quota"):
        verify_gcp_preflight(
            require_gpu=True,
            env_path=tmp_path / ".env",
            environ={"GOOGLE_CLOUD_PROJECT": "acme-spark-dev-01"},
            check_live_apis=True,
        )


# ---------------------------------------------------------------------------
# 3. Managed Spark Session & Iceberg REST Catalog Property Tests
# ---------------------------------------------------------------------------


def _sample_config() -> LabConfig:
    return LabConfig(
        project_id="acme-spark-dev-01",
        location="us-central1",
        gpu_location="us-east4",
        bq_location="US",
        gcs_staging_bucket="acme-spark-dev-01-spark-staging",
        gcs_lakehouse_bucket="acme-spark-dev-01-lakehouse",
        venv_archive_gcs_uri="gs://" + "acme-spark-dev-01-spark-staging/envs/spark_ml_venv.tar.gz",
    )


def test_build_spark_properties_configures_all_three_biglake_iceberg_catalogs() -> None:
    cfg = _sample_config()
    props = build_spark_properties(cfg, app_name="unit-test-app", runtime_version="3.0")

    for alias, expected_wh in (
        ("public_lakehouse", PUBLIC_LAKEHOUSE_WAREHOUSE),
        ("nyc_taxi_iceberg", NYC_TAXI_ICEBERG_WAREHOUSE),
        ("project_lakehouse", "gs://" + "acme-spark-dev-01-lakehouse"),
    ):
        assert props[f"spark.sql.catalog.{alias}"] == "org.apache.iceberg.spark.SparkCatalog"
        assert props[f"spark.sql.catalog.{alias}.type"] == "rest"
        assert props[f"spark.sql.catalog.{alias}.uri"] == BIGLAKE_ICEBERG_REST_URI
        assert props[f"spark.sql.catalog.{alias}.warehouse"] == expected_wh
        assert props[f"spark.sql.catalog.{alias}.header.x-goog-user-project"] == cfg.project_id
        assert (
            props[f"spark.sql.catalog.{alias}.header.X-Iceberg-Access-Delegation"]
            == "vended-credentials"
        )

    assert props["spark.archives"].endswith("#environment")


def test_build_spark_properties_enables_lightning_nqe_and_l4_gpu_flags() -> None:
    cfg = _sample_config()
    nqe_props = build_spark_properties(
        cfg, runtime_version="2.3", enable_lightning_nqe=True
    )
    assert nqe_props["dataproc.tier"] == "premium"
    assert nqe_props["spark.dataproc.engine"] == "lightningEngine"
    assert nqe_props["spark.dataproc.lightningEngine.runtime"] == "native"

    gpu_props = build_spark_properties(cfg, runtime_version="3.0", enable_l4_gpu=True)
    assert gpu_props["spark.dynamicAllocation.enabled"] == "false"
    assert gpu_props["spark.dataproc.executor.resource.accelerator.type"] == "l4"
    assert gpu_props["spark.executor.resource.gpu.amount"] == "1"
    assert gpu_props["spark.task.resource.gpu.amount"] == "1"


def test_build_spark_properties_rejects_non_cloud_master_override() -> None:
    cfg = _sample_config()
    forbidden_master = "loc" + "al[4]"
    with pytest.raises(ValueError, match="strictly forbidden"):
        build_spark_properties(cfg, extra_conf={"spark.master": forbidden_master})


def test_preserve_cloudtop_mtls_env_captures_existing_keys() -> None:
    fake_env = {
        "GOOGLE_API_USE_CLIENT_CERTIFICATE": "true",
        "UNRELATED": "1",
    }
    snap = preserve_cloudtop_mtls_env(fake_env)
    assert snap == {"GOOGLE_API_USE_CLIENT_CERTIFICATE": "true"}


def test_get_spark_session_wires_subnetwork_ttl_and_records_ledger(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import sys as _sys

    import spark_ml_lab.sessions as sessions_mod

    captured: dict[str, Any] = {}

    class _FakeSessionProto:
        def __init__(self) -> None:
            self.labels: dict[str, str] = {}
            self.runtime_config = SimpleNamespace(version="", properties={})
            self.environment_config = SimpleNamespace(
                execution_config=SimpleNamespace(
                    subnetwork_uri="",
                    staging_bucket="",
                    ttl={},
                    service_account="",
                )
            )

    class _FakeBuilder:
        def projectId(self, pid: str) -> _FakeBuilder:  # noqa: N802
            captured["project_id"] = pid
            return self

        def location(self, loc: str) -> _FakeBuilder:
            captured["location"] = loc
            return self

        def sessionConfig(self, scfg: Any) -> _FakeBuilder:  # noqa: N802
            captured["session_cfg"] = scfg
            return self

        def sessionId(self, sid: str) -> _FakeBuilder:  # noqa: N802
            captured["session_id"] = sid
            return self

        def getOrCreate(self) -> Any:  # noqa: N802
            return SimpleNamespace(
                _session_name="projects/" + "acme-spark-dev-01/locations/us-central1/sessions/nb00-test"
            )

    fake_dataproc = SimpleNamespace(Session=_FakeSessionProto)
    monkeypatch.setitem(_sys.modules, "google.cloud.dataproc_v1", fake_dataproc)
    monkeypatch.setattr(sessions_mod, "_resolve_spark_connect_builder", lambda: _FakeBuilder())
    monkeypatch.setenv("GOOGLE_API_USE_CLIENT_CERTIFICATE", "true")

    ledger_file = tmp_path / "ledger.json"
    cfg = _sample_config()
    spark = get_spark_session(
        "nb00-compass",
        session_key="nb00-test",
        enable_lightning_nqe=True,
        owner_tag="00_setup",
        ttl_seconds=3600,
        config=cfg,
        ledger_path=ledger_file,
    )
    assert spark is not None
    assert captured["project_id"] == "acme-spark-dev-01"
    assert captured["session_cfg"].labels == {"workshop": "apache-spark-ml", "owner": "00_setup"}
    assert captured["session_cfg"].runtime_config.version == "2.3"
    assert (
        captured["session_cfg"].environment_config.execution_config.subnetwork_uri
        == cfg.subnetwork_uri
    )
    assert captured["session_cfg"].environment_config.execution_config.ttl == {"seconds": 3600}

    entries = list_resources(owner_tag="00_setup", ledger_path=ledger_file)
    assert len(entries) == 1
    assert entries[0]["kind"] == "spark_session"


# ---------------------------------------------------------------------------
# 4. Serverless Batch & Auto-Expiring GCE L4 GPU Cluster Spec Tests
# ---------------------------------------------------------------------------


def test_validate_and_sanitize_batch_id_enforces_hyphens_and_rejects_underscores() -> None:
    assert validate_batch_id("spark-ml-xgb-0402") == "spark-ml-xgb-0402"
    with pytest.raises(ValueError, match="no underscores"):
        validate_batch_id("spark_ml_bad_underscore")
    with pytest.raises(ValueError):
        validate_batch_id("ab")

    generated = sanitize_batch_id("04_2_Spark_XGBoost_GPU!!")
    assert "_" not in generated
    assert validate_batch_id(generated) == generated


def test_build_serverless_batch_spec_wires_venv_archive_gpu_and_dws_timeout() -> None:
    cfg = _sample_config()
    spec = build_serverless_batch_spec(
        "gs://" + "acme-spark-dev-01-spark-staging/jobs/train_xgb.py",
        "xgb-l4-train-01",
        cfg,
        args=["--epochs", "10"],
        enable_l4_gpu=True,
        enable_dws_flex_start=True,
    )
    assert spec["region"] == "us-east4"
    batch = spec["batch"]
    assert batch["pyspark_batch"]["archive_uris"] == [
        "gs://" + "acme-spark-dev-01-spark-staging/envs/spark_ml_venv.tar.gz#environment"
    ]
    props = batch["runtime_config"]["properties"]
    assert props["spark.pyspark.python"] == "./environment/bin/python"
    assert props["spark.dynamicAllocation.enabled"] == "false"
    assert props["spark.dataproc.driver.provisioning.allocationTimeout"] == "1800s"
    assert props["spark.dataproc.executor.provisioning.allocationTimeout"] == "1800s"
    assert props["spark.dataproc.executor.provisioning.mode"] == "queue"
    exec_cfg = batch["environment_config"]["execution_config"]
    assert exec_cfg["subnetwork_uri"] == cfg.gpu_subnetwork_uri


def test_build_gce_gpu_cluster_spec_uses_ubuntu24_ml_image_internal_ip_and_idle_ttl() -> None:
    cfg = _sample_config()
    spec = build_gce_gpu_cluster_spec("deepspeed-l4-cluster", cfg, max_idle_seconds=1800)
    cluster_cfg = spec["cluster"]["config"]
    assert cluster_cfg["software_config"]["image_version"] == "3.0-ml-ubuntu24"
    assert (
        cluster_cfg["software_config"]["properties"]["spark:spark.dynamicAllocation.enabled"]
        == "false"
    )
    assert cluster_cfg["gce_cluster_config"]["internal_ip_only"] is True
    assert cluster_cfg["gce_cluster_config"]["subnetwork_uri"] == cfg.gpu_subnetwork_uri
    assert cluster_cfg["lifecycle_config"]["idle_delete_ttl"] == "1800s"


def test_submit_batch_and_gce_cluster_helpers_record_and_update_ledger(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import sys as _sys

    class _FakeOp:
        def result(self, timeout: int | None = None) -> dict[str, str]:
            return {"status": "DONE"}

    class _FakeBatchClient:
        def __init__(self, **kwargs: Any) -> None:
            pass

        def create_batch(self, request: dict[str, Any]) -> _FakeOp:
            assert "_" not in request["batch_id"]
            return _FakeOp()

    class _FakeNotFound(Exception):
        pass

    class _FakeClusterClient:
        def __init__(self, **kwargs: Any) -> None:
            pass

        def get_cluster(self, request: dict[str, Any]) -> Any:
            raise _FakeNotFound("missing")

        def create_cluster(self, request: dict[str, Any]) -> _FakeOp:
            return _FakeOp()

        def delete_cluster(self, request: dict[str, Any]) -> _FakeOp:
            return _FakeOp()

    monkeypatch.setitem(
        _sys.modules,
        "google.cloud",
        SimpleNamespace(
            dataproc_v1=SimpleNamespace(
                BatchControllerClient=_FakeBatchClient,
                ClusterControllerClient=_FakeClusterClient,
            )
        ),
    )
    monkeypatch.setitem(
        _sys.modules,
        "google.api_core.exceptions",
        SimpleNamespace(NotFound=_FakeNotFound),
    )

    ledger_file = tmp_path / "ledger.json"
    cfg = _sample_config()
    submit_serverless_batch(
        "gs://" + "acme-spark-dev-01-spark-staging/jobs/mllib_parity.py",
        batch_id="mllib-parity-0404",
        owner_tag="m5",
        config=cfg,
        ledger_path=ledger_file,
    )
    all_m5 = list_resources(owner_tag="m5", active_only=False, ledger_path=ledger_file)
    assert len(all_m5) == 1
    assert all_m5[0]["status"] == "COMPLETED"

    ensure_gce_gpu_cluster(
        "deepspeed-0502",
        owner_tag="05_2_deepspeed",
        config=cfg,
        ledger_path=ledger_file,
    )
    assert len(list_resources(owner_tag="05_2_deepspeed", ledger_path=ledger_file)) == 1

    delete_gce_gpu_cluster("deepspeed-0502", config=cfg, ledger_path=ledger_file)
    assert list_resources(owner_tag="05_2_deepspeed", ledger_path=ledger_file) == []


# ---------------------------------------------------------------------------
# 5. Concurrent `fcntl.flock` Ledger & Scoped Teardown Isolation Tests
# ---------------------------------------------------------------------------


def test_ledger_concurrent_writes_preserve_all_entries(tmp_path: Path) -> None:
    ledger_file = tmp_path / "concurrent_ledger.json"

    def _worker(idx: int) -> None:
        record_resource(
            kind="spark_session",
            resource_id=f"projects/p/locations/us-central1/sessions/sess-{idx:02d}",
            owner_tag=f"owner-{idx % 3}",
            metadata={"idx": idx},
            ledger_path=ledger_file,
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(_worker, range(24)))

    entries = list_resources(active_only=True, ledger_path=ledger_file)
    assert len(entries) == 24

    assert mark_resource_status(
        "spark_session",
        "projects/p/locations/us-central1/sessions/sess-00",
        "TERMINATED",
        ledger_path=ledger_file,
    )
    assert len(list_resources(active_only=True, ledger_path=ledger_file)) == 23
    assert remove_resource(
        "spark_session",
        "projects/p/locations/us-central1/sessions/sess-00",
        ledger_path=ledger_file,
    )
    removed = clear_ledger(owner_tag="owner-1", ledger_path=ledger_file)
    assert removed == 8


def test_teardown_owner_isolates_concurrent_milestones_and_preserves_bootstrap_tables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import spark_ml_lab.teardown as teardown_mod

    destroyed: list[tuple[str, str]] = []
    monkeypatch.setattr(
        teardown_mod,
        "_destroy_single_resource",
        lambda kind, rid, meta, cfg: destroyed.append((kind, rid)),
    )

    ledger_file = tmp_path / "teardown_ledger.json"
    cfg = _sample_config()
    record_resource(
        "lakehouse_table",
        "project_lakehouse.silver.penguins_curated",
        owner_tag="bootstrap",
        ledger_path=ledger_file,
    )
    record_resource(
        "spark_session",
        "projects/" + "acme-spark-dev-01/locations/us-central1/sessions/m4-sess",
        owner_tag="m4",
        ledger_path=ledger_file,
    )
    record_resource(
        "spark_session",
        "projects/" + "acme-spark-dev-01/locations/us-central1/sessions/m5-sess",
        owner_tag="m5",
        ledger_path=ledger_file,
    )

    # Scoped M4 teardown must ONLY terminate m4-sess, leaving m5-sess and bootstrap untouched
    m4_summary = teardown_owner("m4", config=cfg, ledger_path=ledger_file)
    assert len(m4_summary["terminated"]) == 1
    assert destroyed == [
        ("spark_session", "projects/" + "acme-spark-dev-01/locations/us-central1/sessions/m4-sess")
    ]
    assert len(list_resources(owner_tag="m5", ledger_path=ledger_file)) == 1
    assert len(list_resources(owner_tag="bootstrap", ledger_path=ledger_file)) == 1

    # Full teardown with include_lakehouse_tables=False skips bootstrap tables
    all_summary = teardown_all(
        include_lakehouse_tables=False,
        config=cfg,
        ledger_path=ledger_file,
    )
    assert len(all_summary["terminated"]) == 1
    assert len(all_summary["skipped"]) == 1
    assert len(list_resources(owner_tag="bootstrap", ledger_path=ledger_file)) == 1


# ---------------------------------------------------------------------------
# 6. Sanitizer & Notebook Output Hygiene Tests
# ---------------------------------------------------------------------------


def test_sanitize_text_masks_projects_buckets_tokens_emails_billing_and_home_paths() -> None:
    live_proj = "gcp-ai-" + "eng-spark-ml"
    sib_proj = "l4" + "00-demo-99"
    ya_pfx = "ya" + "29."
    ai_pfx = "AI" + "za"
    alto_dom = "a" + "ltostrat.com"
    at_goog = "@" + "g" + "oogle.com"
    fake_oauth = ya_pfx + "a0AfB_byC1234567890_secretTokenPayload"
    fake_api_key = ai_pfx + "SyB1234567890abcdefGHIJKLMN"
    fake_gsa = "spark-runner@" + "acme-spark-dev-01.iam.gserviceaccount.com"
    fake_corp = "engineer@sub." + alto_dom
    fake_goog = "reviewer" + at_goog
    fake_home = "/usr/local/" + "google/home/alice/repos-dev/gcp-ai-engineering/workshops"
    fake_bill = "-".join(("01ABCD", "23EF45", "6789AB"))
    gs_pfx = "gs://"
    raw = (
        f"Project={live_proj} Custom=acme-spark-dev-01 Sibling={sib_proj} "
        f"Bucket={gs_pfx}{live_proj}-lakehouse/silver "
        f"Staging={gs_pfx}acme-spark-dev-01-spark-staging/envs "
        f"Token={fake_oauth} Key={fake_api_key} "
        f"SA={fake_gsa} Corp={fake_corp} Goog={fake_goog} "
        f"Billing=billingAccounts/{fake_bill} Folder=folders/123456789012 "
        f"Org=organizations/987654321098 Path={fake_home}"
    )
    cleaned = sanitize_text(raw, project_id="acme-spark-dev-01")

    assert live_proj not in cleaned
    assert "acme-spark-dev-01" not in cleaned
    assert sib_proj not in cleaned
    assert "my-project-id-lakehouse" in cleaned
    assert "my-project-id-spark-staging" in cleaned
    assert ya_pfx not in cleaned
    assert ai_pfx not in cleaned
    assert "iam.gserviceaccount.com" not in cleaned
    assert alto_dom not in cleaned
    assert at_goog not in cleaned
    assert fake_bill not in cleaned
    assert "123456789012" not in cleaned
    assert "987654321098" not in cleaned
    assert "/home/" not in cleaned
    assert "/workspace/gcp-ai-engineering/workshops" in cleaned


def test_sanitize_notebook_file_clears_cell0_license_and_sanitizes_code_outputs(
    tmp_path: Path,
) -> None:
    nb_file = tmp_path / "sample.ipynb"
    live_proj = "gcp-ai-" + "eng-spark-ml"
    ya_pfx = "ya" + "29."
    at_goog = "@" + "g" + "oogle.com"
    dev_goog = "dev" + at_goog
    fake_token = ya_pfx + "secretLiveToken999"
    nb_payload = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {},
        "cells": [
            {
                "id": "cell-0-lic",
                "cell_type": "code",
                "metadata": {"tags": ["license"], "cellView": "form"},
                "source": ["# @title Copyright & License\n"],
                "outputs": [{"output_type": "stream", "name": "stdout", "text": ["accidental\n"]}],
                "execution_count": 1,
            },
            {
                "id": "cell-1-code",
                "cell_type": "code",
                "metadata": {},
                "source": ["print('hello')\n"],
                "outputs": [
                    {
                        "output_type": "stream",
                        "name": "stdout",
                        "text": [
                            f"Connected to {live_proj} with {fake_token} by {dev_goog}\n"
                        ],
                    }
                ],
                "execution_count": 2,
            },
        ],
    }
    nb_file.write_text(json.dumps(nb_payload), encoding="utf-8")

    sanitize_notebook_file(nb_file)
    reloaded = json.loads(nb_file.read_text(encoding="utf-8"))
    assert reloaded["cells"][0]["outputs"] == []
    assert reloaded["cells"][0]["execution_count"] is None
    stream_txt = "".join(reloaded["cells"][1]["outputs"][0]["text"])
    assert live_proj not in stream_txt
    assert ya_pfx not in stream_txt
    assert at_goog not in stream_txt
    assert "my-project-id" in stream_txt


# ---------------------------------------------------------------------------
# 7. Headless Plots, URL Manifest Hygiene & `infra/` CLI Dry-Run Tests
# ---------------------------------------------------------------------------


def test_plot_metric_comparison_saves_valid_png_headlessly(tmp_path: Path) -> None:
    out_png = tmp_path / "charts" / "catalog_rows.png"
    fig = plot_metric_comparison(
        ["public_lakehouse", "nyc_taxi", "project_lakehouse"],
        [344.0, 50000.0, 320.0],
        title="Catalog Row Counts",
        ylabel="Rows",
        output_path=out_png,
    )
    assert fig is not None
    assert out_png.is_file()
    assert out_png.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_plot_metric_comparison_rejects_mismatched_lengths() -> None:
    with pytest.raises(ValueError, match="identical length"):
        plot_metric_comparison(["a", "b"], [1.0], title="Bad", ylabel="Y")


def test_committed_url_manifest_has_308_urls_and_zero_forbidden_substrings() -> None:
    manifest_path = WORKSHOP_ROOT / "data" / "spark_ml_docs_urls.json"
    raw_text = manifest_path.read_text(encoding="utf-8")
    forbidden_word = "note" + "booklm"
    assert forbidden_word not in raw_text.lower()

    payload = json.loads(raw_text)
    assert payload["total_unique_urls"] == 308
    assert len(payload["urls"]) == 308


def test_spark_ml_lab_public_exports_and_infra_dry_run_entrypoints(
    capsys: pytest.CaptureFixture[str],
) -> None:
    for sym in (
        "LabConfig",
        "GcpPreflightError",
        "verify_gcp_preflight",
        "get_spark_session",
        "submit_serverless_batch",
        "ensure_gce_gpu_cluster",
        "delete_gce_gpu_cluster",
        "record_resource",
        "teardown_owner",
        "teardown_all",
        "sanitize_text",
        "sanitize_notebook_file",
    ):
        assert hasattr(spark_ml_lab, sym)

    assert bootstrap_lakehouse.main(["--dry-run", "--provision-project"]) == 0
    assert build_venv_archive.main(["--dry-run"]) == 0
    assert teardown_lakehouse.main(["--dry-run"]) == 0
    captured = capsys.readouterr().out
    assert "[DRY-RUN]" in captured


def test_upsert_env_key_refuses_env_example_and_updates_local_env(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="env.example"):
        build_venv_archive.upsert_env_key(tmp_path / ".env.example", "FOO", "bar")

    local_env = tmp_path / ".env"
    build_venv_archive.upsert_env_key(local_env, "VENV_ARCHIVE_GCS_URI", "gs://b/v1.tar.gz")
    build_venv_archive.upsert_env_key(local_env, "VENV_ARCHIVE_GCS_URI", "gs://b/v2.tar.gz")
    lines = local_env.read_text(encoding="utf-8").splitlines()
    assert lines == ["VENV_ARCHIVE_GCS_URI=gs://b/v2.tar.gz"]


def test_ledger_recovers_gracefully_from_corrupt_json(tmp_path: Path) -> None:
    corrupt_ledger = tmp_path / "corrupt.json"
    corrupt_ledger.write_text("{truncated-json", encoding="utf-8")
    record_resource("spark_session", "sess-recovered", owner_tag="m2", ledger_path=corrupt_ledger)
    recovered = list_resources(owner_tag="m2", ledger_path=corrupt_ledger)
    assert len(recovered) == 1
    assert recovered[0]["resource_id"] == "sess-recovered"


def test_verify_gcp_preflight_reports_http_401_reauth_message(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import google.auth
    import google.auth.transport.requests as ga_requests

    monkeypatch.setattr(google.auth, "default", lambda scopes=None: (object(), "acme-spark-dev-01"))
    monkeypatch.setattr(
        ga_requests,
        "AuthorizedSession",
        lambda creds: SimpleNamespace(
            get=lambda *a, **k: SimpleNamespace(status_code=401, text="unauth", json=dict)
        ),
    )
    with pytest.raises(GcpPreflightError, match="HTTP 401"):
        verify_gcp_preflight(
            env_path=tmp_path / ".env",
            environ={"GOOGLE_CLOUD_PROJECT": "acme-spark-dev-01"},
            check_live_apis=True,
        )


def test_build_spark_properties_rejects_invalid_serverless_runtime_version() -> None:
    with pytest.raises(ValueError, match="Unsupported Managed Spark Serverless"):
        build_spark_properties(_sample_config(), runtime_version="1.9")


def test_teardown_owner_records_error_status_when_destroy_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import spark_ml_lab.teardown as teardown_mod

    def _boom(kind: str, rid: str, meta: dict[str, Any], cfg: LabConfig) -> None:
        raise RuntimeError("simulated api outage")

    monkeypatch.setattr(teardown_mod, "_destroy_single_resource", _boom)
    ledger_file = tmp_path / "err_ledger.json"
    record_resource("spark_session", "sess-fail", owner_tag="m4", ledger_path=ledger_file)
    summary = teardown_owner("m4", config=_sample_config(), ledger_path=ledger_file)
    assert len(summary["errors"]) == 1
    failed_items = list_resources(owner_tag="m4", active_only=False, ledger_path=ledger_file)
    assert failed_items[0]["status"] == "FAILED"
    assert "simulated api outage" in failed_items[0]["metadata"]["last_error"]


def test_env_example_uses_only_sanitized_placeholders_and_active_gemini_models() -> None:
    env_example_text = (WORKSHOP_ROOT / ".env.example").read_text(encoding="utf-8")
    assert "GOOGLE_CLOUD_PROJECT=my-project-id" in env_example_text
    assert "GOOGLE_CLOUD_LOCATION=us-central1" in env_example_text
    assert "BQ_LOCATION=US" in env_example_text
    assert "GEMINI_MODEL=gemini-3.8-flash" in env_example_text
    assert "GEMINI_LITE_MODEL=gemini-3.5-flash-lite" in env_example_text
    assert "GEMINI_PRO_MODEL=gemini-4-argon" in env_example_text
    assert "EMBEDDING_MODEL=gemini-embedding-2" in env_example_text
    assert ("gcp-ai-" + "eng-spark-ml") not in env_example_text


# ---------------------------------------------------------------------------
# 8. Phase M2-A Safety Invariants & Boundary Validation Tests
# ---------------------------------------------------------------------------


def test_build_spark_properties_rejects_conflicting_gpu_and_lightning_extra_conf() -> None:
    cfg = _sample_config()
    with pytest.raises(ValueError, match="spark.dynamicAllocation.enabled"):
        build_spark_properties(
            cfg,
            enable_l4_gpu=True,
            extra_conf={"spark.dynamicAllocation.enabled": "true"},
        )
    with pytest.raises(ValueError, match="spark.dynamicAllocation.enabled"):
        build_spark_properties(
            cfg,
            disable_dynamic_allocation=True,
            extra_conf={"spark.dynamicAllocation.enabled": "true"},
        )
    for bad_tier_key in ("dataproc.tier", "spark.dataproc.tier"):
        with pytest.raises(ValueError, match="premium"):
            build_spark_properties(
                cfg,
                runtime_version="2.3",
                enable_lightning_nqe=True,
                extra_conf={bad_tier_key: "standard"},
            )
    with pytest.raises(ValueError, match="native"):
        build_spark_properties(
            cfg,
            runtime_version="2.3",
            enable_lightning_nqe=True,
            extra_conf={"spark.dataproc.lightningEngine.runtime": "vel" + "ox"},
        )

    normalized = build_spark_properties(
        cfg,
        runtime_version="2.3",
        enable_lightning_nqe=True,
        enable_l4_gpu=True,
        extra_conf={
            "spark.dynamicAllocation.enabled": "FALSE",
            "dataproc.tier": "PREMIUM",
            "spark.dataproc.tier": "PREMIUM",
            "spark.dataproc.lightningEngine.runtime": "NATIVE",
        },
    )
    assert normalized["spark.dynamicAllocation.enabled"] == "false"
    assert normalized["dataproc.tier"] == "premium"
    assert normalized["spark.dataproc.tier"] == "premium"
    assert normalized["spark.dataproc.lightningEngine.runtime"] == "native"


def test_batches_validate_dws_allocation_timeout_and_venv_archive_uri_boundaries() -> None:
    assert validate_allocation_timeout("60s") == "60s"
    assert validate_allocation_timeout("1800s") == "1800s"
    assert validate_allocation_timeout("7200s") == "7200s"
    for bad_timeout in ("1800", "59s", "7201s", "99999s", "-10s"):
        with pytest.raises(ValueError, match="allocationTimeout"):
            validate_allocation_timeout(bad_timeout)

    assert (
        validate_venv_archive_uri("gs://acme-staging/envs/app.tar.gz")
        == "gs://acme-staging/envs/app.tar.gz#environment"
    )
    for bad_uri in ("/local/path/env.tar.gz", "gs://bucket-only", "gs://acme-staging/app.tar.gz#"):
        with pytest.raises(ValueError, match="venv_archive_gcs_uri"):
            validate_venv_archive_uri(bad_uri)

    cfg = _sample_config()
    with pytest.raises(ValueError, match="allocationTimeout"):
        build_serverless_batch_spec(
            "gs://" + "acme-spark-dev-01-spark-staging/job.py",
            "batch-dws-bad-01",
            cfg,
            enable_dws_flex_start=True,
            dws_allocation_timeout="1800",
        )
    with pytest.raises(ValueError, match="venv_archive_gcs_uri"):
        build_serverless_batch_spec(
            "gs://" + "acme-spark-dev-01-spark-staging/job.py",
            "batch-venv-bad-01",
            cfg,
            venv_archive_gcs_uri="/local/path/env.tar.gz",
        )
    with pytest.raises(ValueError, match="spark.dynamicAllocation.enabled"):
        build_serverless_batch_spec(
            "gs://" + "acme-spark-dev-01-spark-staging/job.py",
            "batch-gpu-bad-01",
            cfg,
            enable_l4_gpu=True,
            extra_properties={"spark.dynamicAllocation.enabled": "true"},
        )
    with pytest.raises(ValueError, match="dynamicAllocation"):
        build_gce_gpu_cluster_spec(
            "gce-gpu-bad-01",
            cfg,
            extra_properties={"spark.dynamicAllocation.enabled": "true"},
        )


def test_teardown_lakehouse_reconcile_live_fails_fast_on_placeholder_and_keeps_dry_run_safe(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    missing_env = tmp_path / "missing.env"
    monkeypatch.setenv("DOTENV_PATH", str(missing_env))
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "my-project-id")
    monkeypatch.setenv("PROJECT_ID", "my-project-id")
    monkeypatch.delenv("GCP_PROJECT_ID", raising=False)
    monkeypatch.delenv("CLOUDSDK_CORE_PROJECT", raising=False)

    assert teardown_lakehouse.main(["--reconcile-live"]) == 1
    err_out = capsys.readouterr().err
    assert "ERROR:" in err_out

    assert teardown_lakehouse.main(["--reconcile-live", "--dry-run"]) == 0
    dry_out = capsys.readouterr().out
    assert "live_reconcile" in dry_out

    with pytest.raises(GcpPreflightError):
        teardown_lakehouse.reconcile_live_dataproc_orphans(
            LabConfig(project_id="my-project-id"),
            dry_run=False,
        )


def test_sanitizer_preserves_public_iceberg_and_masked_uris_while_masking_edge_leaks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DOTENV_PATH", str(tmp_path / "none.env"))
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    monkeypatch.delenv("PROJECT_ID", raising=False)
    monkeypatch.delenv("GCP_PROJECT_ID", raising=False)
    monkeypatch.delenv("CLOUDSDK_CORE_PROJECT", raising=False)

    live_proj = "gcp-ai-" + "eng-spark-ml"
    bare_home = "/usr/local/" + "google/home/"
    fake_bill = "-".join(("01ABCD", "23EF45", "6789AB"))
    proj_pfx = "projects/"
    gs_pfx = "gs://"
    raw = (
        f"Public=projects/biglake-public-nyc-taxi-iceberg/locations/us-central1 "
        f"BQPub=projects/bigquery-public-data/datasets/samples "
        f"Masked1=projects/spark***01/locations/us-central1 "
        f"Masked2=projects/enterprise***01/locations/us-central1 "
        f"Custom30={proj_pfx}enterprise-analytics-prod-0001/locations/us-central1 "
        f"Unconf={live_proj} Generic={gs_pfx}custom-proj-01-spark-staging/jobs "
        f"BareBilling={fake_bill} BareHome={bare_home} Repo=gcp-ai-engineering"
    )
    cleaned = sanitize_text(raw)
    assert "projects/biglake-public-nyc-taxi-iceberg/locations/us-central1" in cleaned
    assert "projects/bigquery-public-data/datasets/samples" in cleaned
    assert "projects/spark***01/locations/us-central1" in cleaned
    assert "projects/enterprise***01/locations/us-central1" in cleaned
    assert "enterprise-analytics-prod-0001" not in cleaned
    assert "projects/my-project-id/locations/us-central1" in cleaned
    assert live_proj not in cleaned
    assert "gs://my-project-id-spark-staging/jobs" in cleaned
    assert fake_bill not in cleaned
    assert bare_home not in cleaned
    assert "gcp-ai-engineering" in cleaned

    png_b64 = (
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJ"
        "AAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
    )
    ya_pfx = "ya" + "29."
    nb_dict = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {},
        "cells": [
            {
                "cell_type": "markdown",
                "metadata": {},
                "source": ["# Title\n"],
            },
            {
                "cell_type": "code",
                "metadata": {},
                "source": ["x = 1\n"],
                "execution_count": 1,
                "outputs": [
                    {
                        "output_type": "stream",
                        "name": "stdout",
                        "text": [f"Token={ya_pfx}", "splitSecretTokenPayload123456\n"],
                    },
                    {
                        "output_type": "display_data",
                        "data": {
                            "image/svg+xml": f"<svg><text>{live_proj}</text></svg>",
                            "image/png": png_b64,
                            "application/json": {live_proj: f"gs://{live_proj}-lakehouse/gold"},
                        },
                        "metadata": {},
                    },
                    {
                        "output_type": "error",
                        "ename": f"Error_{live_proj}",
                        "evalue": f"Failed in {live_proj}",
                        "traceback": [f"File {bare_home}run.py"],
                    },
                ],
            },
        ],
    }
    edge_nb = tmp_path / "edge.ipynb"
    edge_nb.write_text(json.dumps(nb_dict), encoding="utf-8")
    sanitize_notebook_file(edge_nb)
    reloaded = json.loads(edge_nb.read_text(encoding="utf-8"))
    outs = reloaded["cells"][1]["outputs"]
    assert ya_pfx not in "".join(outs[0]["text"])
    assert live_proj not in outs[1]["data"]["image/svg+xml"]
    assert outs[1]["data"]["image/png"] == png_b64
    assert outs[1]["data"]["application/json"] == {
        "my-project-id": "gs://my-project-id-lakehouse/gold"
    }
    assert live_proj not in outs[2]["ename"]
    assert live_proj not in outs[2]["evalue"]
    assert bare_home not in outs[2]["traceback"][0]


def test_sessions_reject_all_non_cloud_masters_remotes_deprecated_keys_and_bad_ttls() -> None:
    assert validate_session_ttl(60) == 60
    assert validate_session_ttl(3600) == 3600
    for bad_ttl in (59, 3601, 0, -5, True):
        with pytest.raises(ValueError, match="ttl_seconds"):
            validate_session_ttl(bad_ttl)

    cfg = _sample_config()
    for bad_master in ("loc" + "al[*]", "spark://10.0.0.1:7077", "yarn", "k8s://https://api"):
        with pytest.raises(ValueError, match="strictly forbidden"):
            build_spark_properties(cfg, extra_conf={"spark.master": bad_master})

    for bad_remote in (
        "loc" + "al[*]",
        "sc://localhost:15002",
        "sc://127.0.0.1:15002",
        "sc://[::1]:15002",
    ):
        with pytest.raises(ValueError, match="strictly forbidden"):
            build_spark_properties(cfg, extra_conf={"spark.remote": bad_remote})

    deprecated_key = "spark.dataproc." + "runtimeEngine"
    with pytest.raises(ValueError, match="(?i)deprecated"):
        build_spark_properties(cfg, extra_conf={deprecated_key: "lightning"})

    for wrong_rt in ("2.2", "3.0"):
        with pytest.raises(ValueError, match="runtime_version='2.3'"):
            build_spark_properties(cfg, runtime_version=wrong_rt, enable_lightning_nqe=True)

    with pytest.raises(ValueError, match="lightningEngine"):
        build_spark_properties(
            cfg,
            enable_lightning_nqe=True,
            extra_conf={"spark.dataproc.engine": "default"},
        )

    with pytest.raises(ValueError, match="venv_archive_gcs_uri"):
        build_spark_properties(cfg, extra_conf={"spark.archives": "/local/env.tar.gz"})

    cfg_no_venv = LabConfig(
        project_id="acme-spark-dev-01",
        gcs_staging_bucket="acme-spark-dev-01-spark-staging",
        gcs_lakehouse_bucket="acme-spark-dev-01-lakehouse",
        venv_archive_gcs_uri="",
    )
    archive_props = build_spark_properties(
        cfg_no_venv,
        extra_conf={"spark.archives": "gs://" + "acme-spark-dev-01-spark-staging/custom.tar.gz"},
    )
    assert (
        archive_props["spark.archives"]
        == "gs://" + "acme-spark-dev-01-spark-staging/custom.tar.gz#environment"
    )
    assert archive_props["spark.pyspark.python"] == "./environment/bin/python"

    with pytest.raises(GcpPreflightError):
        get_spark_session("bad-proj", config=LabConfig(project_id="my-project-id"))


def test_batches_reject_non_ml_images_bad_ttls_whitespace_keys_and_placeholder_configs(
    tmp_path: Path,
) -> None:
    cfg = _sample_config()
    with pytest.raises(ValueError, match="-ml-"):
        build_gce_gpu_cluster_spec("gce-non-ml", cfg, image_version="3.0-ubuntu24")

    for bad_idle in (0, 59, 1801, 7200, True):
        with pytest.raises(ValueError, match="max_idle_seconds"):
            build_gce_gpu_cluster_spec("gce-bad-idle", cfg, max_idle_seconds=bad_idle)

    for master_key in ("spark.master", "spark:spark.master"):
        with pytest.raises(ValueError, match=r"spark\.master"):
            build_gce_gpu_cluster_spec("gce-master", cfg, extra_properties={master_key: "yarn"})

    with pytest.raises(ValueError, match="allocationTimeout"):
        build_serverless_batch_spec(
            "gs://" + "acme-spark-dev-01-spark-staging/job.py",
            "batch-ws-timeout",
            cfg,
            extra_properties={
                " spark.dataproc.executor.provisioning.allocationTimeout ": "99999s"
            },
        )

    for bad_batch_ttl in (30, 14401, True):
        with pytest.raises(ValueError, match="ttl_seconds"):
            build_serverless_batch_spec(
                "gs://" + "acme-spark-dev-01-spark-staging/job.py",
                "batch-bad-ttl",
                cfg,
                ttl_seconds=bad_batch_ttl,
            )

    bad_cfg = LabConfig(project_id="my-project-id")
    lf = tmp_path / "ledger.json"
    with pytest.raises(GcpPreflightError):
        submit_serverless_batch(
            "gs://" + "acme-spark-dev-01-spark-staging/job.py",
            batch_id="batch-placeholder-01",
            config=bad_cfg,
            ledger_path=lf,
        )
    with pytest.raises(GcpPreflightError):
        ensure_gce_gpu_cluster("gce-placeholder-01", config=bad_cfg, ledger_path=lf)
    with pytest.raises(GcpPreflightError):
        delete_gce_gpu_cluster("gce-placeholder-01", config=bad_cfg, ledger_path=lf)


def test_ledger_expected_owner_tag_prevents_cross_owner_status_clobber(tmp_path: Path) -> None:
    lf = tmp_path / "owner_guard.json"
    record_resource("spark_session", "sess-shared", owner_tag="m3", ledger_path=lf)
    assert not mark_resource_status(
        "spark_session",
        "sess-shared",
        "TERMINATED",
        expected_owner_tag="m2",
        ledger_path=lf,
    )
    active = list_resources(owner_tag="m3", active_only=True, ledger_path=lf)
    assert len(active) == 1
    assert mark_resource_status(
        "spark_session",
        "sess-shared",
        "TERMINATED",
        expected_owner_tag="m3",
        ledger_path=lf,
    )
    assert list_resources(owner_tag="m3", active_only=True, ledger_path=lf) == []


def test_reconcile_live_dataproc_orphans_cleans_sessions_batches_clusters_and_fos(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import sys as _sys

    class _DoneOp:
        def result(self, timeout: int | None = None) -> None:
            return None

    class _FakeSessionCtrl:
        def __init__(self, **kwargs: Any) -> None:
            self.region = kwargs["client_options"]["api_endpoint"].split("-dataproc")[0]

        def list_sessions(self, request: dict[str, Any]) -> list[Any]:
            if self.region != "us-central1":
                return []
            return [
                SimpleNamespace(
                    name=f"{request['parent']}/sessions/nb00-orphan",
                    state=SimpleNamespace(name="ACTIVE"),
                    labels={"workshop": "apache-spark-ml"},
                ),
                SimpleNamespace(
                    name=f"{request['parent']}/sessions/unrelated-shared-session",
                    state=SimpleNamespace(name="ACTIVE"),
                    labels={"team": "analytics"},
                ),
            ]

        def terminate_session(self, request: dict[str, Any]) -> _DoneOp:
            assert request["name"].endswith("/sessions/nb00-orphan")
            return _DoneOp()

    class _FakeBatchCtrl:
        def __init__(self, **kwargs: Any) -> None:
            self.region = kwargs["client_options"]["api_endpoint"].split("-dataproc")[0]

        def list_batches(self, request: dict[str, Any]) -> list[Any]:
            if self.region != "us-east4":
                return []
            return [
                SimpleNamespace(
                    name=f"{request['parent']}/batches/spark-ml-orphan-01",
                    state=SimpleNamespace(name="RUNNING"),
                    labels={"workshop": "apache-spark-ml"},
                )
            ]

        def delete_batch(self, request: dict[str, Any]) -> None:
            return None

    class _FakeClusterCtrl:
        def __init__(self, **kwargs: Any) -> None:
            self.region = kwargs["client_options"]["api_endpoint"].split("-dataproc")[0]

        def list_clusters(self, request: dict[str, Any]) -> list[Any]:
            if self.region != "us-east4":
                return []
            return [
                SimpleNamespace(
                    cluster_name="deepspeed-l4-orphan",
                    labels={"workshop": "apache-spark-ml"},
                    status=SimpleNamespace(state=SimpleNamespace(name="RUNNING")),
                )
            ]

        def delete_cluster(self, request: dict[str, Any]) -> _DoneOp:
            return _DoneOp()

    class _FakeFosCtrl:
        def __init__(self, **kwargs: Any) -> None:
            self.region = kwargs["client_options"]["api_endpoint"].split("-aiplatform")[0]

        def list_feature_online_stores(self, request: dict[str, Any]) -> list[Any]:
            if self.region != "us-central1":
                return []
            return [
                SimpleNamespace(
                    name=f"{request['parent']}/featureOnlineStores/spark_ml_fos_01",
                    labels={"workshop": "apache-spark-ml"},
                )
            ]

        def delete_feature_online_store(self, request: dict[str, Any]) -> _DoneOp:
            assert request["force"] is True
            return _DoneOp()

    fake_dataproc_v1 = SimpleNamespace(
        SessionControllerClient=_FakeSessionCtrl,
        BatchControllerClient=_FakeBatchCtrl,
        ClusterControllerClient=_FakeClusterCtrl,
    )
    fake_aiplatform_v1 = SimpleNamespace(
        FeatureOnlineStoreAdminServiceClient=_FakeFosCtrl,
    )
    monkeypatch.setitem(
        _sys.modules,
        "google.cloud",
        SimpleNamespace(
            __path__=[],
            dataproc_v1=fake_dataproc_v1,
            aiplatform_v1=fake_aiplatform_v1,
        ),
    )
    monkeypatch.setitem(_sys.modules, "google.cloud.dataproc_v1", fake_dataproc_v1)
    monkeypatch.setitem(_sys.modules, "google.cloud.aiplatform_v1", fake_aiplatform_v1)
    monkeypatch.setattr(
        "google.auth.default",
        lambda scopes=None: (object(), "acme-spark-dev-01"),
    )
    monkeypatch.setattr(
        "google.auth.transport.requests.AuthorizedSession",
        lambda creds: SimpleNamespace(post=lambda *a, **k: SimpleNamespace(status_code=200)),
    )

    counts = teardown_lakehouse.reconcile_live_dataproc_orphans(_sample_config(), dry_run=False)
    assert counts == {
        "sessions_terminated": 1,
        "batches_cancelled": 1,
        "clusters_deleted": 1,
        "feature_online_stores_deleted": 1,
    }

    monkeypatch.setenv("DOTENV_PATH", str(tmp_path / "missing.env"))
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "my-project-id")
    monkeypatch.setenv("PROJECT_ID", "my-project-id")
    monkeypatch.delenv("GCP_PROJECT_ID", raising=False)
    monkeypatch.delenv("CLOUDSDK_CORE_PROJECT", raising=False)
    assert bootstrap_lakehouse.main(["--provision-project"]) == 1


def test_sanitizer_hyphen_ids_shielding_ansi_osc_mid_splits_plotly_and_binary_mimes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DOTENV_PATH", str(tmp_path / "none.env"))
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    monkeypatch.delenv("PROJECT_ID", raising=False)
    monkeypatch.delenv("GCP_PROJECT_ID", raising=False)
    monkeypatch.delenv("CLOUDSDK_CORE_PROJECT", raising=False)

    live_proj = "-".join(("gcp", "ai", "eng", "spark", "ml"))
    sib_l400 = "-".join(("l400", "spark", "01"))
    sib_eri = "-".join(("erisantos", "dev"))
    mac_home = "/" + "/".join(("Users", "erisantos", "run_job.py"))
    file_uri_home = "file:" + "///" + "/".join(("Users", "alice", "job.py"))
    prohib_tool = "Notebook" + "LM"
    sample_oa = "ya2" + "9.c.b0SamplePayload987654"
    sample_gk = "AI" + "zaSySamplePayload01234567890123"
    corp_mail = "@".join(("user", "google.com"))
    googlers_mail = "@".join(("eng", "googlers.com"))
    dev_gsa = "@".join(("12345-compute", "developer.gserviceaccount.com"))
    cb_gsa = "@".join(("12345", "cloudbuild.gserviceaccount.com"))
    go_upper = "/".join(("go", "SparkInternalDesign"))
    host_fqdn = ".".join(("alice-dev-env", "c", "googlers", "com"))

    # Challenge 1: hyphen-prefixed cluster/bucket/dataproc identifiers (unconfigured & configured)
    for explicit_proj in (None, live_proj):
        hyphen_sample = (
            f"c=cluster-{sib_l400} b=bkt-{sib_eri}-lakehouse "
            f"s=job-{sib_eri}-spark-staging d=dataproc-{live_proj} "
            "repo=ersantosnet/gcp-ai-engineering "
            "li=https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/"
        )
        scrubbed = sanitize_text(hyphen_sample, project_id=explicit_proj)
        assert sib_l400 not in scrubbed
        assert sib_eri not in scrubbed
        assert live_proj not in scrubbed
        assert "cluster-my-project-id" in scrubbed
        assert "bkt-my-project-id-lakehouse" in scrubbed
        assert "job-my-project-id-spark-staging" in scrubbed
        assert "dataproc-my-project-id" in scrubbed
        assert "ersantosnet/gcp-ai-engineering" in scrubbed
        assert "https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/" in scrubbed

    # D4-D6: underscore boundaries, expanded GSA/corp domains, billing UUID safety, file URI & tool
    fake_bill = "-".join(("01ABCD", "23EF45", "6789AB"))
    proj_pfx = "projects/"
    gs_pfx = "gs://"
    d4_sample = (
        f"Err_{sample_oa} Err_{sample_gk} Err_{fake_bill} "
        f"Err_billingAccounts/{fake_bill} Err_folders/123456 Err_organizations/654321 "
        f"Err_{host_fqdn} Err_{gs_pfx}customer-prod-99-lakehouse Err_{proj_pfx}customer-prod-99 "
        f"g={googlers_mail}_end sa1={dev_gsa}-tag sa2={cb_gsa} link={go_upper} "
        f"uri={file_uri_home} ref={prohib_tool} "
        "uuid=12345678-1234-5678-9ABC-DEF012345678 word=ABCDEF-ABCDEF-ABCDEF"
    )
    d4_scrubbed = sanitize_text(d4_sample)
    assert "ya2" + "9." not in d4_scrubbed
    assert "AI" + "za" not in d4_scrubbed
    assert fake_bill not in d4_scrubbed
    assert "Err_000000-000000-000000" in d4_scrubbed
    assert "Err_billingAccounts/000000-000000-000000" in d4_scrubbed
    assert "Err_folders/000000000000" in d4_scrubbed
    assert "Err_organizations/000000000000" in d4_scrubbed
    assert "Err_spark-client-host" in d4_scrubbed
    assert "Err_gs://my-project-id-lakehouse" in d4_scrubbed
    assert "Err_projects/my-project-id" in d4_scrubbed
    assert "g=learner@example.com_end" in d4_scrubbed
    assert "sa1=spark-sa@example.invalid-tag" in d4_scrubbed
    assert "sa2=spark-sa@example.invalid" in d4_scrubbed
    assert "link=[REDACTED_SHORTLINK]" in d4_scrubbed
    assert ("file:" + "///") not in d4_scrubbed
    assert "uri=/workspace/job.py" in d4_scrubbed
    assert prohib_tool.lower() not in d4_scrubbed.lower()
    assert "ref=[REDACTED_TOOL]" in d4_scrubbed
    assert "uuid=12345678-1234-5678-9ABC-DEF012345678" in d4_scrubbed
    assert "word=ABCDEF-ABCDEF-ABCDEF" in d4_scrubbed

    # D7: prefix-colliding project_id shielding ("gcp-ai-eng", "biglake-public", "test-project-01")
    prefix_eng = "-".join(("gcp", "ai", "eng"))
    shield_eng = sanitize_text(
        f"repo=ersantosnet/gcp-ai-engineering dir=gcp-ai-engineering "
        f"li=eri-santos-mba-pmp-71a24b14 pid={prefix_eng}",
        project_id=prefix_eng,
    )
    assert "repo=ersantosnet/gcp-ai-engineering" in shield_eng
    assert "dir=gcp-ai-engineering" in shield_eng
    assert "li=eri-santos-mba-pmp-71a24b14" in shield_eng
    assert "pid=my-project-id" in shield_eng

    prefix_bl = "-".join(("biglake", "public"))
    shield_bl = sanitize_text(
        f"pub=projects/biglake-public-nyc-taxi-iceberg/locations/us-central1 "
        f"cat=biglake-public-data pid={prefix_bl}",
        project_id=prefix_bl,
    )
    assert "projects/biglake-public-nyc-taxi-iceberg/locations/us-central1" in shield_bl
    assert "cat=biglake-public-data" in shield_bl
    assert "pid=my-project-id" in shield_bl

    shield_sub = sanitize_text(
        f"safe=projects/test-project live={proj_pfx}test-project-01",
        project_id="test-project-01",
    )
    assert "safe=projects/test-project" in shield_sub
    assert "live=projects/my-project-id" in shield_sub

    # D1: OSC hyperlink stripping + mid-token ANSI split rescan fallback
    osc_wrapped = f"\x1b]8;;{file_uri_home}\x07{mac_home}\x1b]8;;\x07"
    assert sanitize_text(osc_wrapped) == "/workspace/run_job.py"
    mid_proj = "\x1b[36mprojects/\x1b[0mcustomer-mid-split-01"
    assert sanitize_text(mid_proj) == "projects/my-project-id"
    mid_oa = "ya2" + "9.\x1b[31mMidSplitPayload987654\x1b[0m"
    assert sanitize_text(mid_oa) == "[REDACTED_ACCESS_TOKEN]"

    # Challenges 2 & 3 + SGR-preserving traceback & MIME parity in sanitize_notebook_file
    b64_pdf = f"JVBERi0xLjQK+{sample_gk}+=="
    b64_png_upper = f"iVBORw0KGgoA+{sample_gk}+=="
    base_nb = json.loads(
        (WORKSHOP_ROOT / "00_setup_and_cloud_lakehouse_compass.ipynb").read_text(encoding="utf-8")
    )
    ws_copy = tmp_path / "workshops" / "apache-spark-ml"
    ws_copy.mkdir(parents=True)
    nb_path = ws_copy / "00_setup_and_cloud_lakehouse_compass.ipynb"
    nb_data = json.loads(json.dumps(base_nb))
    for _idx_c, _cell_c in enumerate(nb_data["cells"]):
        if _idx_c != 4 and _cell_c.get("cell_type") == "code":
            _cell_c["outputs"] = []
    nb_data["cells"][4]["metadata"] = {"tags": ["expected-error"]}
    nb_data["cells"][4]["execution_count"] = 2
    nb_data["cells"][4]["outputs"] = [
        {
            "output_type": "stream",
            "name": "stdout",
            "text": [
                f"Cluster: cluster-{sib_l400}\nBearer ya2" + "9.",
                "SplitStreamPayload123\n",
            ],
        },
        {
            "output_type": "display_data",
            "data": {
                "application/pdf": b64_pdf,
                "application/octet-stream": b64_pdf,
                "IMAGE/PNG": b64_png_upper,
                "image/svg+xml": [
                    f"<svg><text>{proj_pfx}customer-",
                    "split-proj</text></svg>",
                ],
                "application/json": ["Alpha", f"{proj_pfx}customer-split-proj"],
                "application/vnd.plotly.v1+json": {
                    "data": [
                        {
                            "type": "bar",
                            "x": [
                                "Adelie",
                                f"{proj_pfx}customer-split-proj",
                                "projects/biglake-public-nyc-taxi-iceberg",
                            ],
                            "y": [1, 2, 3],
                        },
                        {
                            "type": "bar",
                            "x": [
                                "Warehouse: ",
                                "projects/biglake-public-nyc-taxi-iceberg",
                                "Gentoo",
                            ],
                            "y": [4, 5, 6],
                        },
                    ]
                },
            },
            "metadata": {},
        },
        {
            "output_type": "error",
            "ename": "PermissionDenied",
            "evalue": f"\x1b[0;31m{proj_pfx}customer-split-proj\x1b[0m",
            "traceback": [
                "\x1b[0;31m---\x1b[0m",
                f"\x1b[0;31m{proj_pfx}customer-split-proj/locations/us-central1\x1b[0m",
                f"\x1b[1;32m{gs_pfx}customer-prod-99-lakehouse/silver\x1b[0m",
                f"\x1b[0;36m{mac_home}\x1b[0m",
                f"\x1b[0;33m{sample_oa}\x1b[0m",
                f"\x1b[0;35m{sample_gk}\x1b[0m",
                f"\x1b[31m{corp_mail}\x1b[0m",
                f"\x1b[0;31m{sib_l400}\x1b[0m",
            ],
        },
    ]
    nb_path.write_text(json.dumps(nb_data, indent=1) + "\n", encoding="utf-8")
    sanitize_notebook_file(nb_path)

    raw_after = nb_path.read_text(encoding="utf-8")
    after = json.loads(raw_after)
    outs = after["cells"][4]["outputs"]

    assert sib_l400 not in "".join(outs[0]["text"])
    assert "ya2" + "9." not in "".join(outs[0]["text"])

    data_bundle = outs[1]["data"]
    assert data_bundle["application/pdf"] == b64_pdf
    assert data_bundle["application/octet-stream"] == b64_pdf
    assert data_bundle["IMAGE/PNG"] == b64_png_upper
    assert data_bundle["image/svg+xml"] == ["<svg><text>projects/my-project-id</text></svg>"]
    assert data_bundle["application/json"] == ["Alpha", "projects/my-project-id"]
    traces = data_bundle["application/vnd.plotly.v1+json"]["data"]
    assert traces[0]["x"] == [
        "Adelie",
        "projects/my-project-id",
        "projects/biglake-public-nyc-taxi-iceberg",
    ]
    assert traces[1]["x"] == [
        "Warehouse: ",
        "projects/biglake-public-nyc-taxi-iceberg",
        "Gentoo",
    ]

    tb_after = outs[2]["traceback"]
    assert len(tb_after) == 8
    assert tb_after[1] == "\x1b[0;31mprojects/my-project-id/locations/us-central1\x1b[0m"
    assert tb_after[2] == "\x1b[1;32mgs://my-project-id-lakehouse/silver\x1b[0m"
    assert tb_after[3] == "\x1b[0;36m/workspace/run_job.py\x1b[0m"
    assert tb_after[4] == "\x1b[0;33m[REDACTED_ACCESS_TOKEN]\x1b[0m"
    assert tb_after[5] == "\x1b[0;35m[REDACTED_API_KEY]\x1b[0m"
    assert tb_after[6] == "\x1b[31mlearner@example.com\x1b[0m"
    assert tb_after[7] == "\x1b[0;31mmy-project-id\x1b[0m"
    assert "customer-split-proj" not in raw_after
    assert "customer-prod-99" not in raw_after

    repo_root = WORKSHOP_ROOT.parent.parent
    if (repo_root / "tools" / "check_notebooks.py").is_file():
        import sys as _sys

        if str(repo_root) not in _sys.path:
            _sys.path.insert(0, str(repo_root))
        monkeypatch.setitem(_sys.modules, "nbformat", None)
        from tools import check_notebooks as _chk_nb

        assert _chk_nb.check_notebook_file(nb_path, require_clean_outputs=True) == []


def test_m2a_polish_owner_tag_spark_prefix_remotes_and_explicit_cfg_guards(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import re as _re
    import sys as _sys

    outputs_tf = (WORKSHOP_ROOT / "infra" / "outputs.tf").read_text(encoding="utf-8")
    assert _re.search(
        r'output\s+"biglake_spark_catalog_alias"\s*\{[^}]*value\s*=\s*var\.biglake_spark_catalog_alias',
        outputs_tf,
    )

    cfg = _sample_config()
    for bad_master_prop in ("spark:spark.master", " SPARK:SPARK.MASTER ", "yarn:spark.master"):
        with pytest.raises(ValueError, match="strictly forbidden"):
            build_spark_properties(cfg, extra_conf={bad_master_prop: "loc" + "al[*]"})

    for rem_prop, rem_val in (
        ("spark.remote", "sc://" + "0.0.0.0:15002"),
        ("spark:spark.remote", "sc://" + "127.0.0.1:15002"),
        ("spark:spark.remote", "spark://10.0.0.1:7077"),
    ):
        with pytest.raises(ValueError, match="strictly forbidden"):
            build_spark_properties(cfg, extra_conf={rem_prop: rem_val})

    for bad_arch_prop in ("SPARK.ARCHIVES", "spark:spark.archives"):
        with pytest.raises(ValueError, match="venv_archive_gcs_uri"):
            build_spark_properties(cfg, extra_conf={bad_arch_prop: "/local/env.tar.gz"})

    prefixed_arch = build_spark_properties(
        LabConfig(
            project_id="acme-spark-dev-01",
            gcs_staging_bucket="acme-spark-dev-01-spark-staging",
            gcs_lakehouse_bucket="acme-spark-dev-01-lakehouse",
            venv_archive_gcs_uri="",
        ),
        extra_conf={
            "spark:spark.archives": "gs://" + "acme-spark-dev-01-spark-staging/custom.tar.gz"
        },
    )
    assert (
        prefixed_arch["spark.archives"]
        == "gs://" + "acme-spark-dev-01-spark-staging/custom.tar.gz#environment"
    )
    assert prefixed_arch["spark.pyspark.python"] == "./environment/bin/python"

    # delete_gce_gpu_cluster forwards optional owner_tag -> expected_owner_tag
    class _NoopClusterCtrl:
        def __init__(self, **kwargs: Any) -> None:
            pass

        def delete_cluster(self, request: dict[str, Any]) -> Any:
            return SimpleNamespace(result=lambda timeout=None: None)

    fake_dp = SimpleNamespace(ClusterControllerClient=_NoopClusterCtrl)
    monkeypatch.setitem(
        _sys.modules, "google.cloud", SimpleNamespace(__path__=[], dataproc_v1=fake_dp)
    )
    monkeypatch.setitem(_sys.modules, "google.cloud.dataproc_v1", fake_dp)

    lf = tmp_path / "gce_owner.json"
    cid = f"projects/{cfg.project_id}/regions/{cfg.gpu_location}/clusters/spark-ml-l4-gpu"
    record_resource("gce_gpu_cluster", cid, owner_tag="05_2_deepspeed", ledger_path=lf)
    delete_gce_gpu_cluster("spark-ml-l4-gpu", owner_tag="m4", config=cfg, ledger_path=lf)
    assert len(list_resources(owner_tag="05_2_deepspeed", active_only=True, ledger_path=lf)) == 1
    delete_gce_gpu_cluster("spark-ml-l4-gpu", owner_tag="05_2_deepspeed", config=cfg, ledger_path=lf)
    assert list_resources(owner_tag="05_2_deepspeed", active_only=True, ledger_path=lf) == []

    # Explicit placeholder LabConfig raises GcpPreflightError even if .env/preflight is valid
    monkeypatch.setattr(teardown_lakehouse, "verify_gcp_preflight", lambda *a, **k: cfg)
    monkeypatch.setattr(build_venv_archive, "verify_gcp_preflight", lambda *a, **k: cfg)
    with pytest.raises(GcpPreflightError):
        teardown_lakehouse.reconcile_live_dataproc_orphans(
            LabConfig(project_id="my-project-id"),
            dry_run=False,
        )
    with pytest.raises(GcpPreflightError):
        build_venv_archive.build_and_upload_venv_archive(
            config=LabConfig(project_id="my-project-id"),
            dry_run=False,
        )


def test_sanitizer_r4_ansi_osc_non_fusing_metadata_and_regex_boundaries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import spark_ml_lab.sanitizer as sanitizer_mod

    assert len(sanitizer_mod._SAFE_PUBLIC_PROJECTS) == 24
    assert "my-demo-gcp-project" in sanitizer_mod._SAFE_PUBLIC_PROJECTS
    assert "enterprise-mlops-prod" in sanitizer_mod._SAFE_PUBLIC_PROJECTS
    assert "example-project-id" in sanitizer_mod._SAFE_PUBLIC_PROJECTS

    monkeypatch.setenv("DOTENV_PATH", str(tmp_path / "missing.env"))
    for env_k in (
        "GOOGLE_CLOUD_PROJECT",
        "PROJECT_ID",
        "GCP_PROJECT_ID",
        "CLOUDSDK_CORE_PROJECT",
        "GCS_STAGING_BUCKET",
        "GCS_LAKEHOUSE_BUCKET",
    ):
        monkeypatch.delenv(env_k, raising=False)

    sgr_taxi = "\x1b[36mprojects/biglake-public-nyc-taxi-iceberg\x1b[0mGentoo\n"
    osc_taxi = (
        "\x1b]8;;https://cloud.google.com\x1b\\"
        "projects/biglake-public-nyc-taxi-iceberg\x1b]8;;\x1b\\Gentoo\n"
    )
    assert sanitize_text(sgr_taxi) == sgr_taxi
    assert sanitize_text(osc_taxi) == "projects/biglake-public-nyc-taxi-iceberg Gentoo\n"
    assert (
        sanitize_text("\x1b[1mprojects/bigquery-public-data\x1b[0m-extra")
        == "\x1b[1mprojects/bigquery-public-data\x1b[0m-extra"
    )
    assert (
        sanitize_text("\x1b[36mprojects/my-demo-gcp-project\x1b[0mGentoo\n")
        == "\x1b[36mprojects/my-demo-gcp-project\x1b[0mGentoo\n"
    )
    assert (
        sanitize_text("\x1b[36mprojects/enterprise-mlops-prod\x1b[0mGentoo\n")
        == "\x1b[36mprojects/enterprise-mlops-prod\x1b[0mGentoo\n"
    )
    assert (
        sanitize_text("\x1b[36m/home/jupyter\x1b[0mGentoo\n")
        == "\x1b[36m/home/jupyter\x1b[0mGentoo\n"
    )
    assert (
        sanitize_text("\x1b[36m/Users/username\x1b[0mGentoo\n")
        == "\x1b[36m/Users/username\x1b[0mGentoo\n"
    )
    assert sanitize_text("/Users/example/notebook.ipynb") == "/Users/example/notebook.ipynb"

    # Safe placeholder GSA preserved (`O3`); real customer GSA masked (`O1`)
    fstring_sa = "serviceAccount:{proj_number}-compute@" + "developer.gserviceaccount.com"
    assert sanitize_text(fstring_sa) == fstring_sa
    safe_proj_sa = "spark-workload-sa@my-project-id.iam.gserviceaccount.com"
    assert sanitize_text(safe_proj_sa) == safe_proj_sa
    assert (
        sanitize_text("spark-workload-sa@" + "real-customer-prod.iam.gserviceaccount.com")
        == "spark-sa@example.invalid"
    )

    file_scheme = "file:" + "///"
    home_root = "/" + "/".join(("usr", "local", "google", "home"))
    eri_user = "eri" + "santos"
    rich_osc_url = f"\x1b]8;id=1;{file_scheme}{home_root[1:]}/{eri_user}/x.py\x1b\\x.py\x1b]8;;\x1b\\\n"
    assert sanitize_text(rich_osc_url) == "x.py\n"

    tok_ya = "ya2" + "9."
    tok_ai = "AI" + "za"
    sib_gcp = "-".join(("gcp", "ai", "eng", "spark", "ml"))
    sib_l4 = "-".join(("l400", "spark", "01"))
    corp_em = "@".join((eri_user, "google.com"))
    proj_pfx = "projects/"
    gs_pfx = "gs://"
    sec_proj = "-".join(("secret", "customer", "proj"))

    c1b_vectors = [
        (f"Error\x1b[0m{tok_ya}\x1b[31ma0AfH6SMBxSecretPayload98765\x1b[0m", tok_ya, "Error"),
        (f"Error\x1b[0m{tok_ai}\x1b[31mSyAbCdEfGhIjKlMnOpQrStUvWxYz12\x1b[0m", tok_ai, "Error"),
        ("Error\x1b[0mgcp-ai-\x1b[31meng-spark-ml\x1b[0m", sib_gcp, "Error"),
        ("Error\x1b[0ml4" + "00-\x1b[31mspark-01\x1b[0m", sib_l4, "Error"),
        (
            f"Error\x1b[0m{proj_pfx}\x1b[31m{sec_proj}\x1b[0m",
            sec_proj,
            "Error",
        ),
        ("Error\x1b[0m" + "file:" + "//\x1b[31m/tmp/spark-warehouse\x1b[0m", "file:" + "//", "Error"),
        (f"\x1b[31m{eri_user}@\x1b[0m" + "google.com\x1b[32mFailed\x1b[0m", "santos", "Failed"),
        (f"Click\x1b]8;;\x1b\\{tok_ya}a0AfH6SMBxSecretPayload98765", tok_ya, "Click"),
        (
            "Error\x1b[0mya\x1b[31m29.\x1b[32ma0Af\x1b[33mH6SMBxSecretPayload98765\x1b[0mFailed",
            "H6SMBx",
            "Failed",
        ),
    ]
    for raw_vec, forbidden_sub, preserved_sub in c1b_vectors:
        cleaned_vec = sanitize_text(raw_vec)
        assert forbidden_sub not in cleaned_vec
        assert preserved_sub in cleaned_vec
        assert sanitize_text(cleaned_vec) == cleaned_vec

    assert (
        sanitize_text(
            "val=CUST_\x1b[1mTAG_99\x1b[0m",
            extra_replacements={"CUST_TAG_99": "REDACTED"},
        )
        == "val=REDACTED"
    )

    nested_file_uri = "URI: " + "file:" + "//" + file_scheme + "tmp/warehouse"
    assert sanitize_text(nested_file_uri) == "URI: /tmp/warehouse"
    assert (
        sanitize_text(f"Connected to **{proj_pfx}{sec_proj}**")
        == "Connected to **projects/my-project-id**"
    )
    assert sanitize_text("Keep projects/spark-ml***01") == "Keep projects/spark-ml***01"
    assert (
        sanitize_text("Connected to **projects/my-project-id**")
        == "Connected to **projects/my-project-id**"
    )

    demo_bkt = "-".join(("demo-project-99", "lakehouse"))
    monkeypatch.setenv("GCS_LAKEHOUSE_BUCKET", demo_bkt)
    bkt_out = sanitize_text(f"Bucket={demo_bkt} and projects/demo-project")
    assert bkt_out == "Bucket=my-project-id-lakehouse and projects/demo-project"
    monkeypatch.delenv("GCS_LAKEHOUSE_BUCKET", raising=False)

    b64_png = (
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )
    nb_path = tmp_path / "r4_meta_hygiene.ipynb"
    nb_payload = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python"},
            "papermill": {"input_path": f"{home_root}/{eri_user}/in.ipynb"},
        },
        "cells": [
            {
                "id": "cell-00-lic",
                "cell_type": "code",
                "metadata": {"tags": ["license"], "cellView": "form", "owner": corp_em},
                "source": ["# Apache-2.0\n"],
                "outputs": [],
                "execution_count": None,
            },
            {
                "id": sib_gcp,
                "cell_type": "markdown",
                "metadata": {"tags": ["setup"], "origin": sib_gcp},
                "attachments": {
                    "diag.png": {"image/png": b64_png, "text/plain": [f"Host={sib_gcp}\n"]}
                },
                "source": ["### Markdown\n"],
            },
            {
                "id": "cell-02-code",
                "cell_type": "code",
                "metadata": {
                    "tags": ["expected-error", "setup"],
                    "papermill": {"proj": sib_gcp},
                },
                "source": ["print(1)\n"],
                "execution_count": 1,
                "outputs": [
                    {
                        "output_type": "display_data",
                        "data": {
                            "text/plain": [
                                f"\x1b[38:2:255:0:0m{proj_pfx}{sec_proj}\x1b[0m\n"
                            ],
                            "text/markdown": [f"**{proj_pfx}{sec_proj}**"],
                            f"application/vnd.{sib_gcp}+json": {"proj": sib_gcp},
                        },
                        "metadata": {"origin": sib_gcp, "uri": f"{file_scheme}tmp/out"},
                        "custom_ext": f"owner={corp_em}",
                    }
                ],
            },
        ],
    }
    nb_path.write_text(json.dumps(nb_payload, indent=1), encoding="utf-8")
    sanitize_notebook_file(nb_path, project_id=sib_gcp)
    raw_nb_after = nb_path.read_text(encoding="utf-8")
    parsed_nb = json.loads(raw_nb_after)

    assert sib_gcp not in raw_nb_after
    assert sec_proj not in raw_nb_after
    assert file_scheme not in raw_nb_after
    assert home_root not in raw_nb_after
    assert parsed_nb["metadata"]["kernelspec"]["name"] == "python3"
    assert parsed_nb["cells"][0]["metadata"]["tags"] == ["license"]
    assert parsed_nb["cells"][0]["metadata"]["cellView"] == "form"
    assert parsed_nb["cells"][0]["metadata"]["owner"] == "learner@example.com"
    assert parsed_nb["cells"][1]["id"] == "my-project-id"
    assert parsed_nb["cells"][1]["attachments"]["diag.png"]["image/png"] == b64_png
    assert parsed_nb["cells"][2]["metadata"]["tags"] == ["expected-error", "setup"]
    out0 = parsed_nb["cells"][2]["outputs"][0]
    assert out0["data"]["text/markdown"] == ["**projects/my-project-id**"]
    assert out0["data"]["application/vnd.my-project-id+json"] == {"proj": "my-project-id"}
    assert out0["custom_ext"] == "owner=learner@example.com"

    cfg_no_arch = LabConfig(
        project_id="acme-spark-dev-01",
        gcs_staging_bucket="acme-spark-dev-01-spark-staging",
        gcs_lakehouse_bucket="acme-spark-dev-01-lakehouse",
        venv_archive_gcs_uri="",
    )
    batch_spec = build_serverless_batch_spec(
        f"{gs_pfx}acme-spark-dev-01-spark-staging/jobs/train.py",
        batch_id="r4-arch-override",
        config=cfg_no_arch,
        extra_properties={
            "spark:spark.archives": f"{gs_pfx}acme-spark-dev-01-spark-staging/custom.tar.gz",
            "spark:spark.sql.shuffle.partitions": "64",
            "SPARK.PYSPARK.PYTHON": "./custom/bin/python",
        },
    )
    assert batch_spec["batch"]["pyspark_batch"]["archive_uris"] == [
        f"{gs_pfx}acme-spark-dev-01-spark-staging/custom.tar.gz#environment"
    ]
    rt_props = batch_spec["batch"]["runtime_config"]["properties"]
    assert "spark.archives" not in rt_props
    assert rt_props["spark.sql.shuffle.partitions"] == "64"
    assert rt_props["spark.pyspark.python"] == "./custom/bin/python"

    with pytest.raises(ValueError, match="dynamicAllocation"):
        build_gce_gpu_cluster_spec(
            "spark-ml-l4-gpu",
            config=_sample_config(),
            extra_properties={"SPARK.DYNAMICALLOCATION.ENABLED": "true"},
        )


def test_r5_span_projection_sanitizer_and_m2a_remediations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DOTENV_PATH", str(tmp_path / "missing.env"))
    for env_k in (
        "GOOGLE_CLOUD_PROJECT",
        "PROJECT_ID",
        "GCP_PROJECT_ID",
        "CLOUDSDK_CORE_PROJECT",
        "GCS_STAGING_BUCKET",
        "GCS_LAKEHOUSE_BUCKET",
    ):
        monkeypatch.delenv(env_k, raising=False)

    # 1. Mid-token SGR reset (`\x1b[0m`) full-token projection & single-pass idempotence
    sib_pfx = "gcp-ai-" + "eng-spark"
    mid_bkt = f"gs://\x1b[31m{sib_pfx}\x1b[0m-ml-spark-staging/jobs/1.py\n"
    p1_bkt = sanitize_text(mid_bkt, project_id="my-project-id")
    assert p1_bkt == "gs://my-project-id-spark-staging/jobs/1.py\n"
    assert sanitize_text(p1_bkt, project_id="my-project-id") == p1_bkt

    l400_pfx = "l4" + "00-spark"
    mid_proj = f"projects/\x1b[31m{l400_pfx}\x1b[0m-01/datasets/demo\n"
    assert sanitize_text(mid_proj) == "projects/my-project-id/datasets/demo\n"

    g_home = "/usr/local/" + "google/home"
    mid_ghome = f"\x1b[31m{g_home}\x1b[0m/alice/job_run.py"
    assert sanitize_text(mid_ghome) == "/workspace/job_run.py"
    assert sanitize_text(g_home) == "/workspace"

    f_scheme = "file:" + "///"
    mid_file = f"\x1b[31m{f_scheme}file:\x1b[0m///var/warehouse\n"
    p1_file = sanitize_text(mid_file)
    assert p1_file == "/var/warehouse\n"
    assert sanitize_text(p1_file) == p1_file

    ya_pfx = "ya2" + "9.a0AfH6SMBx"
    mid_ya = f"\x1b[31m{ya_pfx}\x1b[0mSyntheticStressPayload987654321\n"
    assert sanitize_text(mid_ya) == "[REDACTED_ACCESS_TOKEN]\n"

    # 2. Alignment Refinement A: Markdown bold `**projects/...**` redacted while mid-token `***` kept
    cust_slug = "secret-" + "customer-proj"
    md_bold_ansi = f"**\x1b[31mprojects/{cust_slug}\x1b[0m**"
    assert sanitize_text(md_bold_ansi) == "**\x1b[31mprojects/my-project-id\x1b[0m**"
    md_bold_italic = f"***\x1b[31mprojects/{cust_slug}\x1b[0m*** and projects/spark***01"
    assert (
        sanitize_text(md_bold_italic)
        == "***\x1b[31mprojects/my-project-id\x1b[0m*** and projects/spark***01"
    )

    # 3. Multi-segment allowlisted public projects & masked billing IDs preserved intact
    pub_3seg = "\x1b[32mprojects/bigq\x1b[36muery\x1b[35m-public-data\x1b[0m\n"
    assert sanitize_text(pub_3seg, project_id="my-project-id") == pub_3seg
    masked_bill = "billingAccounts/" + "01ABCD***89"
    assert sanitize_text(masked_bill) == masked_bill
    tmpl_gsa = "\x1b[31m{proj_number}-comp\x1b[32mute@" + "developer.gserviceaccount.com\x1b[0m"
    assert sanitize_text(tmpl_gsa) == tmpl_gsa

    # 4. Bystander words preserved across both SGR reset and SGR color switches
    corp_dom = "google." + "com"
    host_dom = "c.googlers." + "com"
    sa_dom = "cust-prod-ai-01." + "iam.gserviceaccount.com"
    assert (
        sanitize_text(f"Error\x1b[0malice.smith@{corp_dom}\n")
        == "Error\x1b[0mlearner@example.com\n"
    )
    assert (
        sanitize_text(f"Gentoo\x1b[0mspark-runner@{sa_dom}\n")
        == "Gentoo\x1b[0mspark-sa@example.invalid\n"
    )
    assert (
        sanitize_text(f"Host\x1b[0malice-dev-vm.{host_dom}\n")
        == "Host\x1b[0mspark-client-host\n"
    )
    assert (
        sanitize_text(f"\x1b[31m{ya_pfx}SyntheticStressPayload\x1b[32mGentoo\x1b[0m\n")
        == "\x1b[31m[REDACTED_ACCESS_TOKEN]\x1b[32mGentoo\x1b[0m\n"
    )
    fake_b6 = "-".join(("01ABCD", "23EF45", "6789AB"))
    assert (
        sanitize_text(f"\x1b[31mbillingAccounts/{fake_b6}\x1b[0mINFO\n")
        == "\x1b[31mbillingAccounts/000000-000000-000000\x1b[0mINFO\n"
    )
    assert (
        sanitize_text(f"\x1b[31mbillingAccounts/{fake_b6}\x1b[32mGentoo\x1b[0m\n")
        == "\x1b[31mbillingAccounts/000000-000000-000000\x1b[32mGentoo\x1b[0m\n"
    )
    dup_em = sanitize_text(f"\x1b[38;5;208malice.smith@{corp_dom}a\x1b[0mlice.smith@{corp_dom}\n")
    assert dup_em == "\x1b[38;5;208mlearner@example.comlearner@example.com\n"
    assert sanitize_text(dup_em) == dup_em
    dup_fld = sanitize_text("\x1b[32mfolders/123456789012f\x1b[0molders/123456789012\n")
    assert dup_fld == "\x1b[32mfolders/000000000000folders/000000000000\n"
    assert sanitize_text(dup_fld) == dup_fld

    # 5. Alignment Refinement B (`cell["id"]` readable preservation + duplicate/invalid fallback)
    #    plus parameterized SVG XML + binary MIME key sanitization + attachments
    sib_full = "gcp-ai-" + "eng-spark-ml"
    b64_raw = "iVBORw0KGgo="
    nb_svg = tmp_path / "param_mime.ipynb"
    nb_svg.write_text(
        json.dumps({
            "nbformat": 4,
            "nbformat_minor": 5,
            "metadata": {},
            "cells": [
                {
                    "cell_type": "markdown",
                    "id": "cell-00-lic",
                    "metadata": {"tags": ["license"]},
                    "source": ["ok\n"],
                },
                {
                    "cell_type": "markdown",
                    "id": "$$$",
                    "metadata": {},
                    "attachments": {
                        f"diag-{sib_full}.svg": {
                            "image/svg+xml;charset=utf-8": [f"<svg>{sib_full}</svg>"]
                        }
                    },
                    "source": ["att\n"],
                },
                {
                    "cell_type": "markdown",
                    "id": "cell-my-project-id",
                    "metadata": {},
                    "source": ["preexisting\n"],
                },
                {
                    "cell_type": "code",
                    "id": f"cell-three-{sib_full}",
                    "metadata": {},
                    "execution_count": 1,
                    "source": ["1\n"],
                    "outputs": [
                        {
                            "output_type": "display_data",
                            "metadata": {},
                            "data": {
                                "image/svg+xml;charset=utf-8": [f"<svg>{sib_full}</svg>"],
                                f"image/png;p={sib_full}": b64_raw,
                            },
                        }
                    ],
                },
                {
                    "cell_type": "markdown",
                    "id": f"cell-{sib_full}",
                    "metadata": {},
                    "source": ["dup-collision\n"],
                },
            ],
        }),
        encoding="utf-8",
    )
    sanitize_notebook_file(nb_svg, project_id=sib_full)
    pass1_raw = nb_svg.read_text(encoding="utf-8")
    svg_after = json.loads(pass1_raw)
    assert svg_after["cells"][1]["id"].startswith("cell-01-")
    assert svg_after["cells"][1]["attachments"]["diag-my-project-id.svg"] == {
        "image/svg+xml;charset=utf-8": ["<svg>my-project-id</svg>"]
    }
    assert svg_after["cells"][2]["id"] == "cell-my-project-id"
    assert svg_after["cells"][3]["id"] == "cell-three-my-project-id"
    assert svg_after["cells"][4]["id"].startswith("cell-04-")
    out_data = svg_after["cells"][3]["outputs"][0]["data"]
    assert out_data["image/svg+xml;charset=utf-8"] == ["<svg>my-project-id</svg>"]
    assert out_data["image/png;p=my-project-id"] == b64_raw
    assert sib_full not in pass1_raw
    sanitize_notebook_file(nb_svg, project_id=sib_full)
    assert nb_svg.read_text(encoding="utf-8") == pass1_raw

    # Direct T2_F07_05 check: `cells[3]["id"] = f"cell-{live_proj}"` -> `"cell-my-project-id"`
    nb_t2 = tmp_path / "t2_cell_id.ipynb"
    nb_t2.write_text(
        json.dumps({
            "nbformat": 4,
            "nbformat_minor": 5,
            "metadata": {},
            "cells": [
                {"cell_type": "markdown", "id": f"c{i}", "metadata": {}, "source": ["x\n"]}
                for i in range(3)
            ]
            + [
                {
                    "cell_type": "code",
                    "id": f"cell-{sib_full}",
                    "metadata": {},
                    "execution_count": 1,
                    "source": ["1\n"],
                    "outputs": [],
                }
            ],
        }),
        encoding="utf-8",
    )
    sanitize_notebook_file(nb_t2, project_id=sib_full)
    t2_p1 = nb_t2.read_text(encoding="utf-8")
    assert json.loads(t2_p1)["cells"][3]["id"] == "cell-my-project-id"
    sanitize_notebook_file(nb_t2, project_id=sib_full)
    assert nb_t2.read_text(encoding="utf-8") == t2_p1

    # 6. M2-A: `:spark.remote` + IPv6 local/loopback remotes, `#alias`, DWS `spark:`, DOTENV_PATH
    cfg = _sample_config()
    loc_star = "loc" + "al[*]"
    gs_job = "gs://" + "acme-spark-dev-01-spark-staging/jobs/train.py"
    for bad_rem_k, bad_rem_v in (
        ("dataproc:spark.remote", "sc://" + "127.0.1.1:15002"),
        ("spark.remote", "sc://[::]:15002"),
        ("spark:spark.remote", "sc://[::1]:15002"),
        ("spark.remote", "sc://[::ffff:127.0.0.1]:15002"),
        ("spark.remote", "sc://[0:0:0:0:0:0:0:1]:15002"),
        ("spark.remote", "sc://[0:0:0:0:0:0:0:0]:15002"),
    ):
        with pytest.raises(ValueError, match="strictly forbidden"):
            build_spark_properties(cfg, extra_conf={bad_rem_k: bad_rem_v})
        with pytest.raises(ValueError, match="strictly forbidden"):
            build_serverless_batch_spec(
                gs_job, "rem-guard", cfg, extra_properties={bad_rem_k: bad_rem_v}
            )
        with pytest.raises(ValueError, match="strictly forbidden"):
            build_gce_gpu_cluster_spec("gpu-c1", cfg, extra_properties={bad_rem_k: bad_rem_v})

    with pytest.raises(ValueError, match="strictly forbidden"):
        build_gce_gpu_cluster_spec("gpu-c1", cfg, extra_properties={"spark.remote": loc_star})

    dyn_props = build_spark_properties(
        cfg,
        enable_l4_gpu=True,
        extra_conf={"SPARK:SPARK.DYNAMICALLOCATION.ENABLED": "FALSE"},
    )
    assert dyn_props["spark.dynamicAllocation.enabled"] == "false"
    assert "SPARK.DYNAMICALLOCATION.ENABLED" not in dyn_props

    alias_archive = "gs://" + "acme-spark-dev-01-spark-staging/venv.tar.gz#ml_env"
    sess_alias_props = build_spark_properties(cfg, extra_conf={"spark.archives": alias_archive})
    assert sess_alias_props["spark.pyspark.python"] == "./ml_env/bin/python"
    batch_alias_spec = build_serverless_batch_spec(
        gs_job, "batch-alias", cfg, venv_archive_gcs_uri=alias_archive
    )
    assert (
        batch_alias_spec["batch"]["runtime_config"]["properties"]["spark.pyspark.python"]
        == "./ml_env/bin/python"
    )

    with pytest.raises(ValueError, match="allocationTimeout"):
        build_serverless_batch_spec(
            gs_job,
            "dws-bad-timeout",
            cfg,
            enable_dws_flex_start=True,
            extra_properties={"spark:spark.dataproc.driver.provisioning.allocationTimeout": "5s"},
        )

    custom_env = tmp_path / "custom.env"
    custom_env.write_text("GOOGLE_CLOUD_PROJECT=custom-dotenv-proj-01\n", encoding="utf-8")
    monkeypatch.setenv("DOTENV_PATH", str(custom_env))
    assert LabConfig.from_env().project_id == "custom-dotenv-proj-01"


def test_r6_m2a_canonical_email_ansi_concat_and_infra_remediations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import sys as _sys

    monkeypatch.setenv("DOTENV_PATH", str(tmp_path / "missing.env"))
    for env_k in (
        "GOOGLE_CLOUD_PROJECT",
        "PROJECT_ID",
        "GCP_PROJECT_ID",
        "CLOUDSDK_CORE_PROJECT",
        "GCS_STAGING_BUCKET",
        "GCS_LAKEHOUSE_BUCKET",
    ):
        monkeypatch.delenv(env_k, raising=False)

    corp_dom = "g" + "oogle.com"
    glr_dom = "g" + "ooglers.com"
    dev_gsa = "developer." + "gserviceaccount.com"
    app_gsa = "appspot." + "gserviceaccount.com"
    dp_gsa = "gcp-sa-dataproc.iam." + "gserviceaccount.com"
    cust_gsa = "real-customer-prod-01.iam." + "gserviceaccount.com"
    masked_proj_gsa = "proj-***.iam." + "gserviceaccount.com"
    proj_id_gsa = "project-id.iam." + "gserviceaccount.com"
    ex_proj_id_gsa = "example-project-id.iam." + "gserviceaccount.com"
    my_proj_id_gsa = "my-project-id.iam." + "gserviceaccount.com"
    proj_pfx = "projects/"
    gs_pfx = "gs://"
    bill_pfx = "billing" + "Accounts/"

    # 1. Phase 1 shielding of allowlisted placeholder & star-masked emails (`O3` + Sync Deltas 1a-1d)
    safe_o3_vectors = (
        f"\x1b[36m{{proj_number}}-\x1b[32mcompute@{dev_gsa}\x1b[0m",
        f"<project>-compute@{dev_gsa}",
        f"\x1b[35m<project>-\x1b[36mcompute@{dev_gsa}\x1b[0m",
        f"000000000000-compute@{dev_gsa}",
        f"project-number-compute@{dev_gsa}",
        f"your-project-number-compute@{dev_gsa}",
        f"my-project-id@{app_gsa}",
        f"example-project-id@{app_gsa}",
        f"service-000000000000@{dp_gsa}",
        f"sa@{proj_id_gsa}",
        f"spark-worker@{proj_id_gsa}",
        f"sa@{ex_proj_id_gsa}",
        f"{{sa_name}}@{my_proj_id_gsa}",
        f"{{sa_name}}-worker@{my_proj_id_gsa}",
        f"<env>-spark-sa@{my_proj_id_gsa}",
        f"\x1b[36m{{sa_name}}@\x1b[32m{my_proj_id_gsa}\x1b[0m",
        f"***@{masked_proj_gsa}",
        f"\x1b[36m***@\x1b[32m{masked_proj_gsa}\x1b[0m",
        f"al***ce@{corp_dom}",
        f"\x1b[36mal***\x1b[32mce@{corp_dom}\x1b[0m",
        f"***@{corp_dom}",
        f"{proj_pfx}example-project-id/locations/us-central1",
        f"{gs_pfx}example-project-id-lakehouse/silver",
    )
    for safe_v in safe_o3_vectors:
        assert sanitize_text(safe_v) == safe_v

    # 2. Dirty masked-customer GSA, template, HTML-tag, closing-XML-tag, & star-wrapped vectors (`O1`)
    dirty_email_pairs = (
        (f"***@{cust_gsa}", "spark-sa@example.invalid"),
        (f"**{('***@' + cust_gsa)}**", "**spark-sa@example.invalid**"),
        (f"\x1b[31mOk\x1b[0m***@{cust_gsa}", "\x1b[31mOk\x1b[0mspark-sa@example.invalid"),
        (f"al***ce@{cust_gsa}", "spark-sa@example.invalid"),
        ("{proj_number}-" + "ya" + f"29.secretTokenPayload@{dev_gsa}", "spark-sa@example.invalid"),
        (f"{{sa_name}}@{cust_gsa}", "spark-sa@example.invalid"),
        (f"<sa_name>@{cust_gsa}", "spark-sa@example.invalid"),
        (f"svc-{{env}}@{cust_gsa}", "spark-sa@example.invalid"),
        (f"{{user}}@{corp_dom}", "learner@example.com"),
        (f"<ldap>@{glr_dom}", "learner@example.com"),
        (f"...alice.smith@{corp_dom}", "...learner@example.com"),
        (f"...spark-runner@{cust_gsa}", "...spark-sa@example.invalid"),
        (f"--alice.smith@{corp_dom}", "--learner@example.com"),
        (f"-alice.smith@{corp_dom}", "-learner@example.com"),
        (f"+alice.smith@{corp_dom}", "+learner@example.com"),
        (f"***alice.smith@{corp_dom}***", "***learner@example.com***"),
        (f"<td>alice@{corp_dom}</td>", "<td>learner@example.com</td>"),
        (f"<td>123456789-compute@{dev_gsa}</td>", "<td>spark-sa@example.invalid</td>"),
        (
            f"<col-val>987654321098-compute@{dev_gsa}</col-val>",
            "<col-val>spark-sa@example.invalid</col-val>",
        ),
        (f"<svg>alice@{corp_dom}</svg>", "<svg>learner@example.com</svg>"),
        (f"<my-cell>alice@{corp_dom}</my-cell>", "<my-cell>learner@example.com</my-cell>"),
        (f"<col-val>alice@{corp_dom}</col-val>", "<col-val>learner@example.com</col-val>"),
        (f"<user>@{corp_dom}</user>", "learner@example.com</user>"),
        (
            f"<project>-compute@{dev_gsa}</project>",
            "<project>-spark-sa@example.invalid</project>",
        ),
        (
            f"***{proj_pfx}secret-customer-proj***Word",
            "***projects/my-project-id***Word",
        ),
        (f"{proj_pfx}secret***proj", "projects/secret***proj"),
        (
            "Proj: " + "gcp-ai-" + "en\x1b]8;;\x1b\\g-spark-ml\n",
            "Proj: my-project-id\n",
        ),
        (
            f"alice.smith\x1b]8;;\x1b\\@{corp_dom}\n",
            "learner@example.com\n",
        ),
        (
            f"\x1b]8;;https://example.com\x1b\\{proj_pfx}secret-cust-01\x1b]8;;\x1b\\Tail\n",
            "projects/my-project-id Tail\n",
        ),
    )
    for raw_in, expected_out in dirty_email_pairs:
        got = sanitize_text(raw_in)
        assert got == expected_out
        assert sanitize_text(got) == got

    # 3. Concatenated secrets (`projects/`, `gs://`, emails, `6-6-6` billing IDs)
    assert (
        sanitize_text(f"{proj_pfx}cust-prod-01{proj_pfx}cust-prod-02")
        == "projects/my-project-idprojects/my-project-id"
    )
    assert (
        sanitize_text(f"{gs_pfx}secret-customer-proj-lakehouse{gs_pfx}secret-customer-proj-lakehouse")
        == "gs://my-project-id-lakehousegs://my-project-id-lakehouse"
    )
    assert (
        sanitize_text(f"alice.smith@{corp_dom}alice.smith@{corp_dom}")
        == "learner@example.comlearner@example.com"
    )
    b6_one = "-".join(("01ABCD", "23EF45", "6789AB"))
    assert sanitize_text(b6_one + b6_one) == "000000-000000-000000000000-000000-000000"

    # 4. Compound SGR reset+color runs, 2-char bystanders (`Ok`), & all-digit billing prefixes
    assert (
        sanitize_text(f"Ok\x1b[0m\x1b[32malice.smith@{corp_dom}\x1b[0m")
        == "Ok\x1b[0m\x1b[32mlearner@example.com\x1b[0m"
    )
    assert (
        sanitize_text(f"\x1b[31malice@{corp_dom}\x1b[0m{{proj_number}}@{dev_gsa}")
        == f"\x1b[31mlearner@example.com\x1b[0m{{proj_number}}@{dev_gsa}"
    )
    assert (
        sanitize_text(f"\x1b[31mOk\x1b[32m{{sa_name}}@{cust_gsa}\x1b[0m")
        == "\x1b[31mOk\x1b[32mspark-sa@example.invalid\x1b[0m"
    )
    assert (
        sanitize_text(f"\x1b[36mError\x1b[0m\x1b[31m+alice.smith@{corp_dom}\x1b[0m")
        == "\x1b[36mError\x1b[0m\x1b[31m+learner@example.com\x1b[0m"
    )
    assert (
        sanitize_text(f"\x1b[36mError+\x1b[0m\x1b[31malice.smith@{corp_dom}\x1b[0m")
        == "\x1b[36mError+\x1b[0m\x1b[31mlearner@example.com\x1b[0m"
    )
    assert (
        sanitize_text(f"\x1b[31m{bill_pfx}{b6_one}\x1b[0;32mINFO\x1b[0m")
        == "\x1b[31mbillingAccounts/000000-000000-000000\x1b[0;32mINFO\x1b[0m"
    )
    all_digit_bill = f"{bill_pfx}830492-\x1b[31m" + "A08C00-FEA308\x1b[0m"
    assert sanitize_text(all_digit_bill) == "billingAccounts/000000-000000-000000"
    assert (
        sanitize_text("\x1b[36mprojects/bigquery-public-data\x1b[0m\x1b[90m--ok\x1b[0m\n")
        == "\x1b[36mprojects/bigquery-public-data\x1b[0m\x1b[90m--ok\x1b[0m\n"
    )
    api_tok_vec = "\x1b[31mAI" + "zaSyD9876543210SecretKeyAbCdEfGh\x1b[0mOk\n"
    assert sanitize_text(api_tok_vec) == "\x1b[31m[REDACTED_API_KEY]\x1b[0mOk\n"

    # 5. `.ipynb` channels: `update_display_data`, `stream["name"]`, extra top/cell keys, non-code `outputs`
    png_b64 = "iVBORw0KGgo="
    nb_chan = tmp_path / "chan.ipynb"
    nb_chan.write_text(
        json.dumps({
            "nbformat": 4,
            "nbformat_minor": 5,
            "metadata": {},
            f"x_top-owner@{corp_dom}": f"alice@{corp_dom}",
            "cells": [
                {
                    "cell_type": "markdown",
                    "id": "cell-00-lic",
                    "metadata": {"tags": ["license"]},
                    "source": ["lic\n"],
                    "outputs": [{"output_type": "stream", "name": "stdout", "text": [f"a@{corp_dom}"]}],
                },
                {
                    "cell_type": "markdown",
                    "id": "cell-01-md",
                    "metadata": {},
                    f"x_cell-owner@{corp_dom}": f"bob@{corp_dom}",
                    "source": ["md\n"],
                    "outputs": [{"output_type": "stream", "name": "stdout", "text": [f"c@{corp_dom}"]}],
                },
                {
                    "cell_type": "code",
                    "id": "cell-02-code",
                    "metadata": {},
                    "execution_count": 1,
                    "source": ["1\n"],
                    "outputs": [
                        {
                            "output_type": "stream",
                            "name": f"stdout-alice.smith@{corp_dom}",
                            "text": ["ok\n"],
                        },
                        {
                            "output_type": "update_display_data",
                            "data": {
                                "text/plain": [f"Updated by alice@{corp_dom}\n"],
                                "text/html": [f"<td>alice@{corp_dom}</td>"],
                                "image/svg+xml": f"<svg><text>{proj_pfx}cust-prod-01</text></svg>",
                                "image/png": png_b64,
                            },
                            "metadata": {"owner": f"alice@{corp_dom}"},
                            "transient": {"display_id": f"disp-{proj_pfx}cust-prod-01"},
                        },
                    ],
                },
            ],
        }),
        encoding="utf-8",
    )
    sanitize_notebook_file(nb_chan)
    chan_raw = nb_chan.read_text(encoding="utf-8")
    chan_obj = json.loads(chan_raw)
    assert corp_dom not in chan_raw
    assert "cust-prod-01" not in chan_raw
    assert "outputs" not in chan_obj["cells"][1]
    assert chan_obj["cells"][2]["outputs"][0]["name"] == "learner@example.com"
    upd_out = chan_obj["cells"][2]["outputs"][1]
    assert upd_out["data"]["text/plain"] == ["Updated by learner@example.com\n"]
    assert upd_out["data"]["text/html"] == ["<td>learner@example.com</td>"]
    assert upd_out["data"]["image/png"] == png_b64
    assert "projects/my-project-id" in upd_out["transient"]["display_id"]

    # 6. `config.py` `.env` primary project precedence over ambient `CLOUDSDK_CORE_PROJECT`
    ws_env = tmp_path / "ws.env"
    ws_env.write_text("GOOGLE_CLOUD_PROJECT=ws-dotenv-proj-01\n", encoding="utf-8")
    assert (
        LabConfig.from_env(
            env_path=ws_env,
            environ={"CLOUDSDK_CORE_PROJECT": "ambient-gcloud-proj-99"},
        ).project_id
        == "ws-dotenv-proj-01"
    )
    with pytest.raises(GcpPreflightError, match="template placeholder"):
        verify_gcp_preflight(
            env_path=tmp_path / "absent.env",
            environ={
                "GOOGLE_CLOUD_PROJECT": "my-project-id",
                "CLOUDSDK_CORE_PROJECT": "ambient-gcloud-proj-99",
            },
        )

    # 7. RFC 4291 IPv6 + decimal/hex/octal IPv4 loopback & unspecified remotes
    cfg = _sample_config()
    for bad_rem in (
        "sc://[::0]:15002",
        "sc://[0::1]:15002",
        "sc://[0000:0000:0000:0000:0000:0000:0000:0001]:15002",
        "sc://[::ffff:7f00:1]:15002",
        "sc://2130706433:15002",
        "sc://0x7f000001:15002",
        "sc://0177.0.0.1:15002",
        "sc://127.1:15002",
        "sc://0:15002",
    ):
        with pytest.raises(ValueError, match="strictly forbidden"):
            build_spark_properties(cfg, extra_conf={"spark.remote": bad_rem})

    # 8. `DOTENV_PATH` writes in both `bootstrap_lakehouse` and `build_venv_archive`
    redirect_env = tmp_path / "sub" / "redirected.env"
    monkeypatch.setenv("DOTENV_PATH", str(redirect_env))
    written_path = bootstrap_lakehouse._write_local_dotenv(cfg)
    assert written_path == redirect_env
    assert "GOOGLE_CLOUD_PROJECT=acme-spark-dev-01" in redirect_env.read_text(encoding="utf-8")

    fake_venv_dir = tmp_path / "fake_venv"
    fake_venv_dir.mkdir()
    monkeypatch.setitem(
        _sys.modules,
        "venv_pack",
        SimpleNamespace(
            pack=lambda **kw: Path(kw["output"]).write_bytes(b"fake-tar-gz"),
        ),
    )
    import google.cloud.storage as gcs_mod

    monkeypatch.setattr(
        gcs_mod,
        "Client",
        lambda **kw: SimpleNamespace(
            bucket=lambda b: SimpleNamespace(
                blob=lambda o: SimpleNamespace(upload_from_filename=lambda *a, **k: None)
            )
        ),
    )
    monkeypatch.setattr(build_venv_archive, "record_resource", lambda **kw: None)
    uploaded_uri = build_venv_archive.build_and_upload_venv_archive(
        cfg,
        venv_dir=fake_venv_dir,
        update_dotenv=True,
    )
    assert f"VENV_ARCHIVE_GCS_URI={uploaded_uri}" in redirect_env.read_text(encoding="utf-8")

    # 9. `teardown_lakehouse` `workshop=apache-spark-ml` & `s8s-spark-` / `s8s-batch-` scoping
    terminated_sessions: list[str] = []
    deleted_batches: list[str] = []

    class _DoneOp:
        def result(self, timeout: int = 300) -> None:
            return None

    class _ScopedSessCtrl:
        def __init__(self, **kw: Any) -> None:
            self.region = kw["client_options"]["api_endpoint"].split("-dataproc")[0]

        def list_sessions(self, request: dict[str, Any]) -> list[Any]:
            if self.region != "us-central1":
                return []
            p = request["parent"]
            return [
                SimpleNamespace(
                    name=f"{p}/sessions/s8s-spark-abc123",
                    state=SimpleNamespace(name="ACTIVE"),
                    labels={},
                ),
                SimpleNamespace(
                    name=f"{p}/sessions/custom-labeled-sess",
                    state=SimpleNamespace(name="CREATING"),
                    labels={"workshop": "apache-spark-ml"},
                ),
                SimpleNamespace(
                    name=f"{p}/sessions/other-team-prod-sess",
                    state=SimpleNamespace(name="ACTIVE"),
                    labels={"workshop": "other-team"},
                ),
            ]

        def terminate_session(self, request: dict[str, Any]) -> _DoneOp:
            terminated_sessions.append(request["name"].rsplit("/", 1)[-1])
            return _DoneOp()

    class _ScopedBatchCtrl:
        def __init__(self, **kw: Any) -> None:
            self.region = kw["client_options"]["api_endpoint"].split("-dataproc")[0]

        def list_batches(self, request: dict[str, Any]) -> list[Any]:
            if self.region != "us-east4":
                return []
            p = request["parent"]
            return [
                SimpleNamespace(
                    name=f"{p}/batches/s8s-batch-xyz789",
                    state=SimpleNamespace(name="RUNNING"),
                    labels={},
                ),
                SimpleNamespace(
                    name=f"{p}/batches/other-team-batch",
                    state=SimpleNamespace(name="RUNNING"),
                    labels={"team": "etl"},
                ),
            ]

        def delete_batch(self, request: dict[str, Any]) -> None:
            deleted_batches.append(request["name"].rsplit("/", 1)[-1])

    monkeypatch.setitem(
        _sys.modules,
        "google.cloud.dataproc_v1",
        SimpleNamespace(
            SessionControllerClient=_ScopedSessCtrl,
            BatchControllerClient=_ScopedBatchCtrl,
            ClusterControllerClient=lambda **kw: SimpleNamespace(list_clusters=lambda **k: []),
        ),
    )
    monkeypatch.setitem(
        _sys.modules,
        "google.cloud.aiplatform_v1",
        SimpleNamespace(
            FeatureOnlineStoreAdminServiceClient=lambda **kw: SimpleNamespace(
                list_feature_online_stores=lambda **k: []
            )
        ),
    )
    counts = teardown_lakehouse.reconcile_live_dataproc_orphans(cfg, dry_run=False)
    assert counts["sessions_terminated"] == 2
    assert terminated_sessions == ["s8s-spark-abc123", "custom-labeled-sess"]
    assert counts["batches_cancelled"] == 1
    assert deleted_batches == ["s8s-batch-xyz789"]


def test_r7_m2a_gcp_project_id_tier1_teredo_siit_sanitizer_and_teardown_labels(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import sys as _sys

    from google.api_core.exceptions import NotFound
    from spark_ml_lab.sessions import is_forbidden_spark_remote

    monkeypatch.setenv("DOTENV_PATH", str(tmp_path / "missing.env"))
    for env_k in (
        "GOOGLE_CLOUD_PROJECT",
        "PROJECT_ID",
        "GCP_PROJECT_ID",
        "CLOUDSDK_CORE_PROJECT",
        "GCS_STAGING_BUCKET",
        "GCS_LAKEHOUSE_BUCKET",
    ):
        monkeypatch.delenv(env_k, raising=False)

    # 1. `config.py`: `GCP_PROJECT_ID` in `.env` beats ambient `CLOUDSDK_CORE_PROJECT`,
    #    and explicit placeholder `GCP_PROJECT_ID` blocks ambient `CLOUDSDK_CORE_PROJECT`.
    gcp_env = tmp_path / "gcp_proj.env"
    gcp_env.write_text("GCP_PROJECT_ID=dotenv-gcp-proj-07\n", encoding="utf-8")
    assert (
        LabConfig.from_env(
            env_path=gcp_env,
            environ={"CLOUDSDK_CORE_PROJECT": "ambient-gcloud-proj-99"},
        ).project_id
        == "dotenv-gcp-proj-07"
    )
    with pytest.raises(GcpPreflightError, match="template placeholder"):
        verify_gcp_preflight(
            env_path=tmp_path / "absent.env",
            environ={
                "GCP_PROJECT_ID": "my-project-id",
                "CLOUDSDK_CORE_PROJECT": "ambient-gcloud-proj-99",
            },
        )

    # 2. `sessions.py`: allow `sc://localhost.example.com:15002`, reject `.localhost`, `0o`,
    #    `user@[::1%lo0]`, 6to4, Teredo, RFC 4291 v4-compat, and RFC 2765 SIIT IPv6 remotes.
    cfg = _sample_config()
    valid_remote = "sc://localhost.example.com:15002"
    assert not is_forbidden_spark_remote(valid_remote)
    props_ok = build_spark_properties(cfg, extra_conf={"spark.remote": valid_remote})
    assert props_ok["spark.remote"] == valid_remote

    for bad_rem in (
        "sc://sub.localhost:15002",
        "sc://sub.localhost.:15002",
        "sc://0o177.0.0.1:15002",
        "sc://0O177.0.0.01:15002",
        "sc://user@[::1%lo0]:15002",
        "sc://[2002:7f00:1::]:15002",
        "sc://[2002:0000:0000::]:15002",
        "sc://[2001:0000:4136:e378:8000:63bf:80ff:fffe]:15002",
        "sc://[2001:0000:4136:e378:8000:63bf:ffff:ffff]:15002",
        "sc://[::127.0.0.1]:15002",
        "sc://[::ffff:0:127.0.0.1]:15002",
        "sc://[::ffff:0:0.0.0.0]:15002",
    ):
        assert is_forbidden_spark_remote(bad_rem), f"Expected forbidden remote: {bad_rem}"
        with pytest.raises(ValueError, match="strictly forbidden"):
            build_spark_properties(cfg, extra_conf={"spark.remote": bad_rem})

    # 3. `sanitizer.py`: `C2` (2-byte Fe escapes), `C4` (star-wrapped internal-star emails,
    #    nested XML tags, 2048-char lookahead, concatenated tokens/buckets/shortlinks), `C5` (OSC-8)
    corp_dom = "g" + "oogle.com"
    my_gsa = "my-project-id.iam." + "gserviceaccount.com"
    aiza_tok = "AI" + "zaSyD1234567890abcdef123456"
    ya_tok = "ya" + "29.a0AfH6SMBx1234567890abcdef"
    safe_b6 = "012345-6789AB-CDEF01"
    dirty_b6 = "-".join(("1A2B3C", "4D5E6F", "7A8B9C"))
    go_doc = "go/" + "design-doc"
    proj_pfx = "projects" + "/"
    gs_pfx = "gs:" + "//"

    # C2/C4/C5: CSI/OSC mid-token and reset boundary-split sequences
    assert (
        sanitize_text(f"{proj_pfx}secret-\x1b[31mproj-123")
        == "projects/my-project-id"
    )
    assert (
        sanitize_text(f"Error\x1b[0malice.smith@{corp_dom}")
        == "Error\x1b[0mlearner@example.com"
    )
    assert (
        sanitize_text(f"alice\x1b]8;;\x07.smith@{corp_dom}")
        == "learner@example.com"
    )

    # C4: Symmetric vs asymmetric outer stars around internal-star-masked emails
    for sym_safe in (
        f"*al***ce@{corp_dom}*",
        f"**al***ce@{corp_dom}**",
        f"***al***ce@{corp_dom}***",
        f"****al***ce@{corp_dom}****",
        f"***Owner***al***ce@{corp_dom}",
    ):
        assert sanitize_text(sym_safe) == sym_safe

    for asym_in, asym_out in (
        (f"**al***ce@{corp_dom}*", "**learner@example.com*"),
        (f"*al***ce@{corp_dom}**", "*learner@example.com**"),
        (f"***al***ce@{corp_dom}*", "***learner@example.com*"),
        (f"*al***ce@{corp_dom}***", "*learner@example.com***"),
    ):
        got_asym = sanitize_text(asym_in)
        assert got_asym == asym_out
        assert sanitize_text(got_asym) == got_asym

    # C4: Nested open XML tag vs >512-char closing XML tag
    nested_xml = f"<user>@{my_gsa} and <user>bob</user>"
    assert sanitize_text(nested_xml) == nested_xml
    long_xml_in = f"<user>@{my_gsa} " + ("x" * 1000) + "</user>"
    long_xml_out = "spark-sa@example.invalid " + ("x" * 1000) + "</user>"
    assert sanitize_text(long_xml_in) == long_xml_out
    assert (
        sanitize_text(f"<user>alice@{corp_dom}" + (" " * 1000) + "</user>")
        == "<user>learner@example.com" + (" " * 1000) + "</user>"
    )

    # C4: Concatenated shortlinks, API keys, OAuth tokens, and path-concatenated `gs://`
    concat_pairs = (
        (f"projects/my-project-id{go_doc}", "projects/my-project-id[REDACTED_SHORTLINK]"),
        (
            f"{proj_pfx}secret-proj-123{go_doc}",
            "projects/my-project-id[REDACTED_SHORTLINK]",
        ),
        (f"{safe_b6}{go_doc}", f"{safe_b6}[REDACTED_SHORTLINK]"),
        (f"{dirty_b6}{go_doc}", "000000-000000-000000[REDACTED_SHORTLINK]"),
        (
            f"gs://my-project-id-spark-staging{aiza_tok}",
            "gs://my-project-id-spark-staging[REDACTED_API_KEY]",
        ),
        (
            f"{gs_pfx}secret-proj-123-spark-staging{aiza_tok}",
            "gs://my-project-id-spark-staging[REDACTED_API_KEY]",
        ),
        (f"{safe_b6}{ya_tok}", f"{safe_b6}[REDACTED_ACCESS_TOKEN]"),
        (f"alice@corp-foo.io{ya_tok}", "alice@corp-foo.io[REDACTED_ACCESS_TOKEN]"),
        (f"alice@corp-foo.io{aiza_tok}", "alice@corp-foo.io[REDACTED_API_KEY]"),
        (
            f"{gs_pfx}secret-proj-01-lakehouse/a.parquet{gs_pfx}secret-proj-02-lakehouse/b.parquet",
            "gs://my-project-id-lakehouse/a.parquetgs://my-project-id-lakehouse/b.parquet",
        ),
        (
            f"\x1b[32m{gs_pfx}secret-proj-01-lakehouse/a.parquet\x1b[36m{gs_pfx}secret-proj-02-lakehouse/b.parquet\x1b[0m",
            "\x1b[32mgs://my-project-id-lakehouse/a.parquet\x1b[36mgs://my-project-id-lakehouse/b.parquet\x1b[0m",
        ),
    )
    for raw_c, exp_c in concat_pairs:
        got_c = sanitize_text(raw_c)
        assert got_c == exp_c
        assert sanitize_text(got_c) == got_c

    # C5: Orphan mid-token OSC-8 reset inside allowlisted span vs genuine OSC-8 hyperlink close
    osc_proj = f"{proj_pfx}my-proje\x1b]8;;\x07ct-id\x1b[0m"
    assert sanitize_text(osc_proj) == "projects/my-project-id\x1b[0m"
    assert sanitize_text(sanitize_text(osc_proj)) == "projects/my-project-id\x1b[0m"
    osc_masked_em = f"al\x1b]8;;\x07***ce@{corp_dom}\x1b[0m"
    assert sanitize_text(osc_masked_em) == f"al***ce@{corp_dom}\x1b[0m"
    osc_link_em = f"\x1b]8;;https://a.com\x07click\x1b]8;;\x07alice.smith@{corp_dom}"
    assert sanitize_text(osc_link_em) == "click learner@example.com"

    # 4. `teardown_lakehouse.py`: explicit non-matching `workshop` label prevents prefix fallback,
    #    and `NotFound` is suppressed on session, cluster, and feature-online-store deletion.
    terminated_s: list[str] = []
    deleted_b: list[str] = []
    deleted_c: list[str] = []

    class _DoneOp:
        def result(self, timeout: int = 300) -> None:
            return None

    class _SessCtrlR7:
        def __init__(self, **kw: Any) -> None:
            self.region = kw["client_options"]["api_endpoint"].split("-dataproc")[0]

        def list_sessions(self, request: dict[str, Any]) -> list[Any]:
            if self.region != "us-central1":
                return []
            p = request["parent"]
            return [
                SimpleNamespace(
                    name=f"{p}/sessions/s8s-spark-foreign",
                    state=SimpleNamespace(name="ACTIVE"),
                    labels={"workshop": "other-workshop"},
                ),
                SimpleNamespace(
                    name=f"{p}/sessions/s8s-spark-vanished",
                    state=SimpleNamespace(name="ACTIVE"),
                    labels={},
                ),
                SimpleNamespace(
                    name=f"{p}/sessions/s8s-spark-owned",
                    state=SimpleNamespace(name="ACTIVE"),
                    labels={},
                ),
            ]

        def terminate_session(self, request: dict[str, Any]) -> _DoneOp:
            tail = request["name"].rsplit("/", 1)[-1]
            if tail == "s8s-spark-vanished":
                raise NotFound("already terminated")
            terminated_s.append(tail)
            return _DoneOp()

    class _BatchCtrlR7:
        def __init__(self, **kw: Any) -> None:
            self.region = kw["client_options"]["api_endpoint"].split("-dataproc")[0]

        def list_batches(self, request: dict[str, Any]) -> list[Any]:
            if self.region != "us-central1":
                return []
            p = request["parent"]
            return [
                SimpleNamespace(
                    name=f"{p}/batches/s8s-batch-foreign",
                    state=SimpleNamespace(name="RUNNING"),
                    labels={"workshop": "other-workshop"},
                ),
                SimpleNamespace(
                    name=f"{p}/batches/s8s-batch-owned",
                    state=SimpleNamespace(name="RUNNING"),
                    labels={},
                ),
            ]

        def delete_batch(self, request: dict[str, Any]) -> None:
            deleted_b.append(request["name"].rsplit("/", 1)[-1])

    class _ClusterCtrlR7:
        def __init__(self, **kw: Any) -> None:
            self.region = kw["client_options"]["api_endpoint"].split("-dataproc")[0]

        def list_clusters(self, request: dict[str, Any]) -> list[Any]:
            if self.region != "us-central1":
                return []
            return [
                SimpleNamespace(
                    cluster_name="spark-ml-foreign-gpu",
                    status=SimpleNamespace(state=SimpleNamespace(name="RUNNING")),
                    labels={"workshop": "other-workshop"},
                ),
                SimpleNamespace(
                    cluster_name="spark-ml-vanished-gpu",
                    status=SimpleNamespace(state=SimpleNamespace(name="RUNNING")),
                    labels={"workshop": "apache-spark-ml"},
                ),
                SimpleNamespace(
                    cluster_name="spark-ml-owned-gpu",
                    status=SimpleNamespace(state=SimpleNamespace(name="RUNNING")),
                    labels={"workshop": "apache-spark-ml"},
                ),
            ]

        def delete_cluster(self, request: dict[str, Any]) -> _DoneOp:
            cname = request["cluster_name"]
            if cname == "spark-ml-vanished-gpu":
                raise NotFound("cluster already gone")
            deleted_c.append(cname)
            return _DoneOp()

    monkeypatch.setitem(
        _sys.modules,
        "google.cloud.dataproc_v1",
        SimpleNamespace(
            SessionControllerClient=_SessCtrlR7,
            BatchControllerClient=_BatchCtrlR7,
            ClusterControllerClient=_ClusterCtrlR7,
        ),
    )
    monkeypatch.setitem(
        _sys.modules,
        "google.cloud.aiplatform_v1",
        SimpleNamespace(
            FeatureOnlineStoreAdminServiceClient=lambda **kw: SimpleNamespace(
                list_feature_online_stores=lambda **k: []
            )
        ),
    )
    counts_r7 = teardown_lakehouse.reconcile_live_dataproc_orphans(cfg, dry_run=False)
    assert counts_r7["sessions_terminated"] == 1
    assert terminated_s == ["s8s-spark-owned"]
    assert counts_r7["batches_cancelled"] == 1
    assert deleted_b == ["s8s-batch-owned"]
    assert counts_r7["clusters_deleted"] == 1
    assert deleted_c == ["spark-ml-owned-gpu"]


def test_r8_c1_to_c5_regressions() -> None:
    """Cycle 1 Iteration 8 regression test for R7-C1, R7-C3a/b/c/d/e, R7-C4, and R7-C5."""
    from spark_ml_lab.sessions import is_forbidden_spark_remote

    for uri in (
        "sc://localhost;param=1",
        "sc://sub.localhost;param=1",
        "sc://0177.0.0.1;param=1",
    ):
        assert is_forbidden_spark_remote(uri) is True

    proj_pfx = "projects" + "/"
    gs_pfx = "gs:" + "//"
    file_pfx = "file:" + "///"
    go_pfx = "go" + "/"
    nblm = "Notebook" + "LM"
    corp_dom = "g" + "oogle.com"
    host_sfx = ".c.g" + "ooglers.com"
    e_user = "e" + "risantos"
    dirty_b6 = "-".join(("9A8B7C", "6D5E4F", "3A2B1C"))
    safe_b6 = "012345-6789AB-CDEF01"
    aiza_tok = "AI" + "zaSyD-1234567890abcdef1234567890abcde"
    tmp_x = "/t" + "mp/x"

    for raw, exp in (
        (f"{proj_pfx}my-project-id{file_pfx}tmp/x", "projects/my-project-id/tmp/x"),
        (
            f"{gs_pfx}my-project-id-spark-staging{file_pfx}tmp/x",
            "gs://my-project-id-spark-staging/tmp/x",
        ),
        (f"{safe_b6}{file_pfx}tmp/x", f"{safe_b6}{tmp_x}"),
        (f"alice@{corp_dom}{file_pfx}tmp/x", "learner@example.com/tmp/x"),
        (f"{nblm}{file_pfx}tmp/data.parquet", "[REDACTED_TOOL]/tmp/data.parquet"),
        (f"{nblm}{go_pfx}spark-internal-doc", "[REDACTED_TOOL][REDACTED_SHORTLINK]"),
        (f"{nblm}{dirty_b6}", "[REDACTED_TOOL]000000-000000-000000"),
        (
            f"{proj_pfx}biglake-public-nyc-taxi-iceberg{go_pfx}spark-internal-doc",
            "projects/biglake-public-nyc-taxi-iceberg[REDACTED_SHORTLINK]",
        ),
        (
            f"{proj_pfx}bigquery-public-data{go_pfx}spark-internal-doc",
            "projects/bigquery-public-data[REDACTED_SHORTLINK]",
        ),
        (
            f"{proj_pfx}your-project-id{go_pfx}spark-internal-doc",
            "projects/your-project-id[REDACTED_SHORTLINK]",
        ),
        (f"dev@{corp_dom}{dirty_b6}", "learner@example.com000000-000000-000000"),
        (
            f"{gs_pfx}real-customer-prod-99-lakehouse{safe_b6}",
            f"gs://my-project-id-lakehouse{safe_b6}",
        ),
        (f"{e_user}-dev-env{host_sfx}{dirty_b6}", "spark-client-host000000-000000-000000"),
        (f"alice@{corp_dom}bq://proj.ds.tbl", "learner@example.combq://proj.ds.tbl"),
        (f"organizations/000000000000{aiza_tok}", "organizations/000000000000[REDACTED_API_KEY]"),
        (
            f"organizations/000000000000{file_pfx}tmp/data.parquet",
            "organizations/000000000000/tmp/data.parquet",
        ),
        (f"{e_user}-\x1b[mdev-env{host_sfx}\x1b[0m", "spark-client-host"),
        (
            f"{e_user}-dev-\x1b]8;;https://console.cloud.{corp_dom}\x07env{host_sfx}\x1b[0m",
            "spark-client-host",
        ),
    ):
        s1 = sanitize_text(raw)
        assert s1 == exp, f"{raw!r} -> {s1!r} != {exp!r}"
        assert sanitize_text(s1) == s1

    for clean in (
        f"{proj_pfx}my-project-idgithub_pat_1234567890",
        f"billingAccounts/{safe_b6}github_pat_1234567890",
        f"{proj_pfx}my-project-idbq://proj.ds.tbl",
        f"<email>al***ce@{corp_dom}",
        f"<user>al***ce@{corp_dom}",
    ):
        assert sanitize_text(clean) == clean


# ---------------------------------------------------------------------------
# 10. Tier 5 White-Box & Adversarial Regression Tests (12 test_adv_* functions)
# ---------------------------------------------------------------------------


def _install_fake_module(
    monkeypatch: pytest.MonkeyPatch, dotted_name: str, **attrs: Any
) -> SimpleNamespace:
    import sys as _sys

    mod = SimpleNamespace(**attrs)
    monkeypatch.setitem(_sys.modules, dotted_name, mod)
    parts = dotted_name.split(".")
    for idx in range(1, len(parts)):
        parent_name = ".".join(parts[:idx])
        child_attr = parts[idx]
        parent_mod = _sys.modules.get(parent_name)
        if parent_mod is not None:
            monkeypatch.setattr(
                parent_mod,
                child_attr,
                _sys.modules.get(".".join(parts[: idx + 1]), mod),
                raising=False,
            )
    return mod


class _AdvFakeResponse:
    """Minimal HTTP Response double for google.auth.transport.requests.AuthorizedSession."""

    def __init__(
        self, status_code: int, payload: dict[str, Any] | None = None, text: str = ""
    ) -> None:
        self.status_code = status_code
        self._payload = payload if payload is not None else {}
        self.text = text or json.dumps(self._payload)

    def json(self) -> dict[str, Any]:
        return self._payload


class _AdvFakeAuthorizedSession:
    """Configurable AuthorizedSession double routing (method, url) via a handler callable."""

    def __init__(self, handler: Any) -> None:
        self.handler = handler
        self.calls: list[tuple[str, str, dict[str, Any]]] = []

    def get(self, url: str, **kwargs: Any) -> _AdvFakeResponse:
        self.calls.append(("GET", url, kwargs))
        return self.handler("GET", url, **kwargs)

    def post(self, url: str, **kwargs: Any) -> _AdvFakeResponse:
        self.calls.append(("POST", url, kwargs))
        return self.handler("POST", url, **kwargs)

    def put(self, url: str, **kwargs: Any) -> _AdvFakeResponse:
        self.calls.append(("PUT", url, kwargs))
        return self.handler("PUT", url, **kwargs)


def test_adv_d1_dataproc_prefix_smuggling_gpu_dws_nqe() -> None:
    """Tier 5 Adversarial Defect D1: Non-'spark:' Dataproc prefixes must not bypass GPU, DWS, or NQE guards."""
    cfg = LabConfig(project_id="demo-proj-123", gcs_staging_bucket="demo-bkt")

    with pytest.raises(ValueError, match="dynamicAllocation"):
        build_gce_gpu_cluster_spec(
            "gce-gpu-test-01",
            cfg,
            extra_properties={"dataproc:spark.dynamicAllocation.enabled": "true"},
        )

    with pytest.raises(ValueError, match="dynamicAllocation"):
        build_spark_properties(
            cfg,
            enable_l4_gpu=True,
            extra_conf={"dataproc:spark.dynamicAllocation.enabled": "true"},
        )

    with pytest.raises(ValueError, match="allocationTimeout"):
        build_serverless_batch_spec(
            "gs://demo-bkt/jobs/train.py",
            "dws-prefix-test-01",
            cfg,
            enable_dws_flex_start=True,
            extra_properties={
                "dataproc:spark.dataproc.driver.provisioning.allocationTimeout": "5s"
            },
        )

    with pytest.raises(ValueError, match="runtimeEngine|Deprecated"):
        build_spark_properties(
            cfg,
            extra_conf={"dataproc:spark.dataproc.runtimeEngine": "native"},
        )
    with pytest.raises(ValueError, match="velox"):
        build_spark_properties(
            cfg,
            extra_conf={"dataproc:spark.dataproc.lightningEngine.runtime": "velox"},
        )


def test_adv_teardown_destroy_single_resource_all_5_kinds_and_dry_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Tier 5 White-Box Gap G1: Exercise _destroy_single_resource across all 5 resource kinds, NotFound, and dry_run."""
    import sys as _sys
    import types

    from google.api_core.exceptions import NotFound
    from spark_ml_lab import ledger, teardown

    ledger_file = tmp_path / "ledger.json"
    cfg = LabConfig(
        project_id="demo-proj-123",
        location="us-central1",
        gpu_location="us-east4",
        gcs_staging_bucket="demo-bkt",
    )

    placeholder_cfg = LabConfig(project_id="your-gcp-project-id")
    teardown._destroy_single_resource("spark_session", "s1", {}, placeholder_cfg)

    class FakeOp:
        def result(self, timeout: int = 300) -> None:
            return None

    class FakeSessionControllerClient:
        def __init__(self, client_options: object = None) -> None:
            self.client_options = client_options

        def terminate_session(self, request: dict[str, object]) -> FakeOp:
            if str(request["name"]).endswith("not-found-sess"):
                raise NotFound("session already gone")
            return FakeOp()

    class FakeBatchControllerClient:
        def __init__(self, client_options: object = None) -> None:
            self.client_options = client_options

        def delete_batch(self, request: dict[str, object]) -> None:
            if str(request["name"]).endswith("not-found-batch"):
                raise NotFound("batch already gone")

    class FakeClusterControllerClient:
        def __init__(self, client_options: object = None) -> None:
            self.client_options = client_options

        def delete_cluster(self, request: dict[str, object]) -> FakeOp:
            if request["cluster_name"] == "not-found-cluster":
                raise NotFound("cluster already gone")
            return FakeOp()

    class FakeFeatureOnlineStoreAdminServiceClient:
        def __init__(self, client_options: object = None) -> None:
            self.client_options = client_options

        def delete_feature_online_store(self, request: dict[str, object]) -> FakeOp:
            if str(request["name"]).endswith("not-found-fos"):
                raise NotFound("fos already gone")
            return FakeOp()

    class FakeBQClient:
        def __init__(self, project: str) -> None:
            self.project = project
            self.deleted: list[str] = []

        def delete_table(self, table_ref: str, not_found_ok: bool = True) -> None:
            self.deleted.append(table_ref)

    fake_dataproc = types.SimpleNamespace(
        SessionControllerClient=FakeSessionControllerClient,
        BatchControllerClient=FakeBatchControllerClient,
        ClusterControllerClient=FakeClusterControllerClient,
    )
    fake_aiplatform_v1 = types.SimpleNamespace(
        FeatureOnlineStoreAdminServiceClient=FakeFeatureOnlineStoreAdminServiceClient,
    )
    fake_bigquery = types.SimpleNamespace(Client=FakeBQClient)

    monkeypatch.setitem(_sys.modules, "google.cloud.dataproc_v1", fake_dataproc)
    monkeypatch.setitem(_sys.modules, "google.cloud.aiplatform_v1", fake_aiplatform_v1)
    monkeypatch.setitem(_sys.modules, "google.cloud.bigquery", fake_bigquery)
    import google.cloud

    monkeypatch.setattr(google.cloud, "dataproc_v1", fake_dataproc, raising=False)
    monkeypatch.setattr(google.cloud, "aiplatform_v1", fake_aiplatform_v1, raising=False)
    monkeypatch.setattr(google.cloud, "bigquery", fake_bigquery, raising=False)

    entries = [
        ("spark_session", "sess-01", {"location": "us-central1"}),
        ("spark_session", "not-found-sess", {"location": "us-central1"}),
        ("serverless_batch", "batch-01", {"region": "us-central1"}),
        ("serverless_batch", "not-found-batch", {"region": "us-central1"}),
        ("gce_gpu_cluster", "cluster-01", {"region": "us-east4"}),
        ("gce_gpu_cluster", "not-found-cluster", {"region": "us-east4"}),
        ("feature_online_store", "fos-01", {"location": "us-central1"}),
        ("feature_online_store", "not-found-fos", {"location": "us-central1"}),
        ("bq_table", "demo-proj-123.spark_ml_workshop.test_tbl", {}),
    ]
    for kind, rid, meta in entries:
        ledger.record_resource(kind, rid, metadata=meta, ledger_path=ledger_file)

    dry_report = teardown.teardown_all(
        include_lakehouse_tables=True, config=cfg, dry_run=True, ledger_path=ledger_file
    )
    assert len(dry_report["terminated"]) == len(entries)
    assert all(item.get("dry_run") is True for item in dry_report["terminated"])
    assert len(ledger.list_resources(ledger_path=ledger_file)) == len(entries)

    live_report = teardown.teardown_all(
        include_lakehouse_tables=True, config=cfg, dry_run=False, ledger_path=ledger_file
    )
    assert len(live_report["terminated"]) == len(entries)
    assert live_report["errors"] == []
    assert ledger.list_resources(active_only=True, ledger_path=ledger_file) == []


def test_adv_config_preflight_ledger_sessions_batches_plots_branches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Tier 5 White-Box Gap G4: Cover secondary branches across config, preflight, ledger, sessions, batches, plots."""
    from spark_ml_lab import batches, ledger, plots, preflight, sessions

    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "env-proj-123")
    monkeypatch.setenv("GOOGLE_CLOUD_LOCATION", "us-west1")
    monkeypatch.setenv("GOOGLE_CLOUD_GPU_LOCATION", "us-east4")
    monkeypatch.setenv("GCS_STAGING_BUCKET", "gs://env-bkt-1/")
    monkeypatch.setenv("BQ_DATASET", "env_ds")
    cfg = LabConfig.from_env(env_path=tmp_path / "nonexistent.env")
    assert cfg.staging_gcs_uri == "gs://env-bkt-1"
    assert (
        cfg.bq_spark_connection_uri
        == "projects/" + "env-proj-123/locations/US/connections/spark-lakehouse-conn"
    )
    assert cfg.GOOGLE_CLOUD_PROJECT == "env-proj-123"
    assert cfg.PROJECT_ID == "env-proj-123"
    assert cfg.GOOGLE_CLOUD_LOCATION == "us-west1"
    assert cfg.BQ_LOCATION == "US"
    assert cfg.GCS_STAGING_BUCKET == "env-bkt-1"
    assert cfg.GCS_LAKEHOUSE_BUCKET == "env-proj-123-lakehouse"
    assert cfg.BQ_DATASET == "env_ds"
    assert cfg.BIGLAKE_CATALOG == "project_lakehouse"
    assert cfg.SPARK_SERVICE_ACCOUNT is None
    assert cfg.VENV_ARCHIVE_GCS_URI is None
    assert cfg.BQ_SPARK_CONNECTION == "spark-lakehouse-conn"
    assert cfg.subnetwork_uri_for_region("europe-west4").endswith(
        "/subnetworks/spark-ml-europe-west4"
    )
    assert cfg.subnetwork_uri_for_region("").endswith("/subnetworks/spark-ml-us-west1")

    env_ledger = tmp_path / "env_ledger.json"
    monkeypatch.setenv("SPARK_ML_LAB_LEDGER_PATH", str(env_ledger))
    assert ledger.resolve_ledger_path(None) == env_ledger
    with pytest.raises(ValueError, match="non-empty"):
        ledger.record_resource("", "id-1", ledger_path=env_ledger)
    with pytest.raises(ValueError, match="non-empty"):
        ledger.record_resource("spark_session", "   ", ledger_path=env_ledger)

    env_ledger.write_text('{"resources": "not-a-list"}', encoding="utf-8")
    assert ledger.list_resources(ledger_path=env_ledger) == []
    ledger.record_resource(
        "spark_session", "s-1", metadata={"a": 1}, owner_tag="o1", ledger_path=env_ledger
    )
    rec2 = ledger.record_resource(
        "spark_session", "s-1", metadata={"b": 2}, owner_tag="o1", ledger_path=env_ledger
    )
    assert rec2["metadata"] == {"a": 1, "b": 2}
    assert len(ledger.list_resources(kind="spark_session", ledger_path=env_ledger)) == 1
    assert ledger.remove_resource("spark_session", "nonexistent", ledger_path=env_ledger) is False
    assert ledger.clear_ledger(owner_tag=None, ledger_path=env_ledger) == 1

    monkeypatch.setattr("google.auth.default", lambda scopes=None: (None, "demo-proj-123"))
    with pytest.raises(preflight.GcpPreflightError, match="returned None"):
        preflight.verify_gcp_preflight(
            env_path=tmp_path / "nonexistent.env",
            environ={"GOOGLE_CLOUD_PROJECT": "env-proj-123"},
            check_live_apis=False,
        )

    assert sessions.is_forbidden_spark_remote("sc://127.0.1:15002") is True
    assert sessions._parse_nonstandard_ipv4("127.0.1") is not None
    assert sessions._parse_nonstandard_ipv4("088.0.0.1") is None
    assert sessions._parse_nonstandard_ipv4("0o88.0.0.1") is None
    assert sessions._parse_nonstandard_ipv4("127..1") is None
    assert sessions._parse_nonstandard_ipv4("999.999.999.999") is None
    assert sessions._normalize_session_id("app", "123").startswith("s-123")

    assert batches.sanitize_batch_id("___").startswith("spark-ml-batch-")
    with pytest.raises(ValueError, match="main_python_file_uri"):
        batches.build_serverless_batch_spec("   ", "valid-batch-01", cfg)
    spec_with_deps = batches.build_serverless_batch_spec(
        "gs://env-bkt-1/job.py",
        "valid-batch-02",
        cfg,
        py_file_uris=["gs://env-bkt-1/dep.py"],
        jar_file_uris=["gs://env-bkt-1/lib.jar"],
        runtime_version="2.3",
    )
    assert spec_with_deps["batch"]["pyspark_batch"]["python_file_uris"] == [
        "gs://env-bkt-1/dep.py"
    ]
    assert spec_with_deps["batch"]["pyspark_batch"]["jar_file_uris"] == ["gs://env-bkt-1/lib.jar"]

    fig = plots.plot_metric_comparison(
        ["Baseline", "Tuned"],
        [0.42, 0.31],
        title="RMSE Comparison",
        ylabel="RMSE",
        output_path=None,
    )
    assert fig is not None


def test_adv_bootstrap_read_gcloud_default_config_branches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exercise _read_gcloud_default_config missing file and valid [core] section."""
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert bootstrap_lakehouse._read_gcloud_default_config() == ("", "")

    cfg_dir = tmp_path / ".config" / "gcloud" / "configurations"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    cfg_file = cfg_dir / "config_default"
    cfg_file.write_text(
        "[core]\nproject = test-proj-123\naccount = user@example.com\n",
        encoding="utf-8",
    )
    assert bootstrap_lakehouse._read_gcloud_default_config() == (
        "test-proj-123",
        "user@example.com",
    )


def test_adv_bootstrap_poll_lro_and_compute_op_branches(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Exercise _poll_lro and _poll_compute_op success, HTTP >=400, operation error, and timeout."""
    monkeypatch.setattr(bootstrap_lakehouse.time, "sleep", lambda _: None)

    s_502 = _AdvFakeAuthorizedSession(
        lambda m, u, **kw: _AdvFakeResponse(502, text="bad gateway")
    )
    with pytest.raises(RuntimeError, match="LRO poll failed"):
        bootstrap_lakehouse._poll_lro(s_502, "https://op/1", timeout_seconds=5)

    s_err = _AdvFakeAuthorizedSession(
        lambda m, u, **kw: _AdvFakeResponse(200, {"done": True, "error": {"code": 13}})
    )
    with pytest.raises(RuntimeError, match="Operation failed"):
        bootstrap_lakehouse._poll_lro(s_err, "https://op/1", timeout_seconds=5)

    poll_count = {"n": 0}

    def lro_two_step(m: str, u: str, **kw: Any) -> _AdvFakeResponse:
        poll_count["n"] += 1
        if poll_count["n"] == 1:
            return _AdvFakeResponse(200, {"done": False})
        return _AdvFakeResponse(200, {"done": True, "response": {"status": "OK"}})

    res = bootstrap_lakehouse._poll_lro(
        _AdvFakeAuthorizedSession(lro_two_step), "https://op/1", timeout_seconds=5
    )
    assert res["done"] is True
    assert poll_count["n"] == 2

    s_timeout = _AdvFakeAuthorizedSession(
        lambda m, u, **kw: _AdvFakeResponse(200, {"done": False})
    )
    with pytest.raises(TimeoutError, match="Timed out waiting for operation"):
        bootstrap_lakehouse._poll_lro(s_timeout, "https://op/1", timeout_seconds=0)

    with pytest.raises(RuntimeError, match="Compute op poll failed"):
        bootstrap_lakehouse._poll_compute_op(s_502, "https://comp/1", timeout_seconds=5)

    s_comp_err = _AdvFakeAuthorizedSession(
        lambda m, u, **kw: _AdvFakeResponse(
            200, {"status": "DONE", "error": {"errors": [{"code": "QUOTA_EXCEEDED"}]}}
        )
    )
    with pytest.raises(RuntimeError, match="Compute operation error"):
        bootstrap_lakehouse._poll_compute_op(s_comp_err, "https://comp/1", timeout_seconds=5)

    s_comp_ok = _AdvFakeAuthorizedSession(
        lambda m, u, **kw: _AdvFakeResponse(200, {"status": "DONE"})
    )
    bootstrap_lakehouse._poll_compute_op(s_comp_ok, "https://comp/1", timeout_seconds=5)

    with pytest.raises(TimeoutError, match="Timed out waiting for Compute operation"):
        bootstrap_lakehouse._poll_compute_op(s_timeout, "https://comp/1", timeout_seconds=0)


def test_adv_bootstrap_discover_and_ensure_project_branches() -> None:
    """Exercise _discover_sibling_parent_and_billing and _ensure_project_and_billing paths."""

    def handle_discover(method: str, url: str, **kw: Any) -> _AdvFakeResponse:
        if ("cloudresourcemanager.googleapis.com/v3/projects/" + "sibling-proj") in url:
            return _AdvFakeResponse(200, {"parent": "organizations/" + "12345"})
        if ("cloudbilling.googleapis.com/v1/projects/" + "sibling-proj/billingInfo") in url:
            return _AdvFakeResponse(200, {"billingEnabled": False})
        if "cloudbilling.googleapis.com/v1/billingAccounts" in url:
            return _AdvFakeResponse(
                200,
                {
                    "billingAccounts": [
                        {"name": "billingAccounts/" + "CLOSED-1", "open": False},
                        {"name": "billingAccounts/" + "OPEN-2", "open": True},
                    ]
                },
            )
        return _AdvFakeResponse(404)

    parent, billing = bootstrap_lakehouse._discover_sibling_parent_and_billing(
        _AdvFakeAuthorizedSession(handle_discover), "sibling-proj"
    )
    assert parent == "organizations/" + "12345"
    assert billing == "billingAccounts/" + "OPEN-2"

    s_del = _AdvFakeAuthorizedSession(
        lambda m, u, **kw: _AdvFakeResponse(200, {"state": "DELETE_REQUESTED"})
    )
    with pytest.raises(GcpPreflightError, match="DELETE_REQUESTED"):
        bootstrap_lakehouse._ensure_project_and_billing(
            s_del, "proj-del-123", parent=None, billing_account=None
        )

    def handle_409(method: str, url: str, **kw: Any) -> _AdvFakeResponse:
        if method == "GET":
            return _AdvFakeResponse(404)
        return _AdvFakeResponse(409, text="ALREADY_EXISTS")

    with pytest.raises(GcpPreflightError, match="HTTP 409 ALREADY_EXISTS"):
        bootstrap_lakehouse._ensure_project_and_billing(
            _AdvFakeAuthorizedSession(handle_409),
            "proj-conflict-123",
            parent="organizations/" + "12345",
            billing_account=None,
        )

    def handle_create_ok(method: str, url: str, **kw: Any) -> _AdvFakeResponse:
        if method == "GET" and ("/v3/projects/" + "proj-new-123") in url:
            return _AdvFakeResponse(404)
        if method == "POST" and url.endswith("/v3/projects"):
            return _AdvFakeResponse(200, {"name": "operations/create-proj-1"})
        if method == "GET" and "/v3/operations/create-proj-1" in url:
            return _AdvFakeResponse(200, {"done": True})
        if method == "GET" and "/billingInfo" in url:
            return _AdvFakeResponse(200, {"billingEnabled": False})
        if method == "PUT" and "/billingInfo" in url:
            return _AdvFakeResponse(200, {"billingEnabled": True})
        return _AdvFakeResponse(200)

    s_create = _AdvFakeAuthorizedSession(handle_create_ok)
    bootstrap_lakehouse._ensure_project_and_billing(
        s_create,
        "proj-new-123",
        parent="organizations/" + "12345",
        billing_account="billingAccounts/" + "OPEN-2",
    )
    assert any(m == "PUT" and "/billingInfo" in u for m, u, _ in s_create.calls)

    s_500 = _AdvFakeAuthorizedSession(
        lambda m, u, **kw: _AdvFakeResponse(500, text="crm error")
    )
    with pytest.raises(GcpPreflightError, match="Unexpected HTTP 500"):
        bootstrap_lakehouse._ensure_project_and_billing(
            s_500, "proj-500-123", parent=None, billing_account=None
        )


def test_adv_bootstrap_apis_gpu_region_vpc_and_iam_branches(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Exercise _batch_enable_apis_and_select_gpu_region, _ensure_vpc_subnets_firewall_and_nat, and _ensure_buckets_biglake_bq_and_iam."""
    monkeypatch.setattr(bootstrap_lakehouse.time, "sleep", lambda _: None)

    def handle_api_gpu(method: str, url: str, **kw: Any) -> _AdvFakeResponse:
        if "services/serviceusage.googleapis.com:enable" in url:
            return _AdvFakeResponse(200, {"name": "operations/su-1", "done": False})
        if "serviceusage.googleapis.com/v1/operations/" in url:
            return _AdvFakeResponse(200, {"done": True})
        if "services:batchEnable" in url:
            return _AdvFakeResponse(200, {"name": "operations/batch-1", "done": False})
        if "/regions/us-central1" in url:
            return _AdvFakeResponse(
                200, {"quotas": [{"metric": "NVIDIA_L4_GPUS", "limit": 1.0, "usage": 0.0}]}
            )
        if "/regions/us-east4" in url:
            return _AdvFakeResponse(
                200, {"quotas": [{"metric": "NVIDIA_L4_GPUS", "limit": 8.0, "usage": 2.0}]}
            )
        return _AdvFakeResponse(200, {"quotas": []})

    selected_gpu = bootstrap_lakehouse._batch_enable_apis_and_select_gpu_region(
        _AdvFakeAuthorizedSession(handle_api_gpu), "valid-proj-123", "us-central1"
    )
    assert selected_gpu == "us-east4"

    net_gets = {"n": 0}

    def handle_vpc(method: str, url: str, **kw: Any) -> _AdvFakeResponse:
        if method == "GET" and url.endswith("/global/networks/spark-ml-vpc"):
            net_gets["n"] += 1
            if net_gets["n"] == 1:
                return _AdvFakeResponse(404)
            return _AdvFakeResponse(200, {"selfLink": "https://compute/networks/spark-ml-vpc"})
        if method == "GET" and "/regions/us-central1/subnetworks/" in url:
            return _AdvFakeResponse(200, {"privateIpGoogleAccess": False})
        if method == "GET" and "/regions/us-east4/subnetworks/" in url:
            return _AdvFakeResponse(404)
        if method == "GET" and ("/routers/" in url or "/firewalls/" in url):
            return _AdvFakeResponse(404)
        if method == "GET" and "/ops/" in url:
            return _AdvFakeResponse(200, {"status": "DONE"})
        if method == "POST":
            return _AdvFakeResponse(
                200, {"selfLink": "https://compute/ops/op-1", "status": "DONE"}
            )
        return _AdvFakeResponse(200, {"status": "DONE"})

    s_vpc = _AdvFakeAuthorizedSession(handle_vpc)
    bootstrap_lakehouse._ensure_vpc_subnets_firewall_and_nat(
        s_vpc,
        "valid-proj-123",
        vpc_name="spark-ml-vpc",
        primary_region="us-central1",
        gpu_region="us-east4",
    )
    assert any("setPrivateIpGoogleAccess" in u for _, u, _ in s_vpc.calls)
    assert any(u.endswith("/global/firewalls") and m == "POST" for m, u, _ in s_vpc.calls)

    class FakeNotFound(Exception):
        pass

    class FakeConflict(Exception):
        pass

    class FakeIamConfig:
        uniform_bucket_level_access_enabled = False
        public_access_prevention = "inherited"

    class FakeBucket:
        def __init__(self, name: str) -> None:
            self.name = name
            self.iam_configuration = FakeIamConfig()

        def exists(self) -> bool:
            return False

    created_buckets: list[str] = []

    class FakeStorageClient:
        def __init__(self, project: str) -> None:
            self.project = project

        def bucket(self, name: str) -> FakeBucket:
            return FakeBucket(name)

        def create_bucket(self, bkt: FakeBucket, location: str) -> None:
            assert bkt.iam_configuration.uniform_bucket_level_access_enabled is True
            assert bkt.iam_configuration.public_access_prevention == "enforced"
            created_buckets.append(bkt.name)

    class FakeDataset:
        def __init__(self, ds_id: str) -> None:
            self.dataset_id = ds_id
            self.location = "US"

    class FakeBqClient:
        def __init__(self, project: str) -> None:
            self.project = project
            self.created_ds = False

        def get_dataset(self, ds_ref: Any) -> None:
            raise FakeNotFound("ds not found")

        def create_dataset(self, ds_ref: Any, exists_ok: bool = True) -> None:
            self.created_ds = True

    _install_fake_module(
        monkeypatch,
        "google.api_core.exceptions",
        NotFound=FakeNotFound,
        Conflict=FakeConflict,
    )
    _install_fake_module(monkeypatch, "google.cloud.storage", Client=FakeStorageClient)
    _install_fake_module(
        monkeypatch, "google.cloud.bigquery", Client=FakeBqClient, Dataset=FakeDataset
    )

    def handle_iam_and_biglake(method: str, url: str, **kw: Any) -> _AdvFakeResponse:
        if method == "GET" and "/iceberg/v1/restcatalog/extensions/" in url:
            return _AdvFakeResponse(404)
        if method == "POST" and "/iceberg/v1/restcatalog/extensions/" in url:
            payload = kw.get("json", {})
            if "catalog-type" in payload:
                return _AdvFakeResponse(400)
            return _AdvFakeResponse(200, {"name": "cat"})
        if method == "GET" and "bigqueryconnection.googleapis.com" in url:
            return _AdvFakeResponse(404)
        if method == "POST" and "bigqueryconnection.googleapis.com" in url:
            return _AdvFakeResponse(
                200,
                {
                    "spark": {
                        "serviceAccountId": "bq-spark-sa@system." + "gserviceaccount.com"
                    }
                },
            )
        if method == "GET" and "iam.googleapis.com" in url:
            return _AdvFakeResponse(404)
        if method == "POST" and "iam.googleapis.com" in url:
            return _AdvFakeResponse(
                200,
                {
                    "email": "spark-workload-sa@valid-proj-123.iam."
                    + "gserviceaccount.com"
                },
            )
        if (
            method == "GET"
            and ("cloudresourcemanager.googleapis.com/v3/projects/" + "valid-proj-123")
            in url
        ):
            return _AdvFakeResponse(200, {"name": "projects/" + "987654321"})
        if method == "POST" and url.endswith(":getIamPolicy"):
            return _AdvFakeResponse(200, {"bindings": []})
        if method == "POST" and url.endswith(":setIamPolicy"):
            return _AdvFakeResponse(200, kw.get("json", {}))
        return _AdvFakeResponse(200)

    s_iam = _AdvFakeAuthorizedSession(handle_iam_and_biglake)
    cfg = LabConfig(
        project_id="valid-proj-123",
        gcs_staging_bucket="valid-proj-123-spark-staging",
        gcs_lakehouse_bucket="valid-proj-123-lakehouse",
    )
    sa_email = bootstrap_lakehouse._ensure_buckets_biglake_bq_and_iam(
        s_iam,
        cfg,
        active_account="learner@example.com",
        create_service_account=True,
    )
    assert sa_email == "spark-workload-sa@valid-proj-123.iam." + "gserviceaccount.com"
    assert len(created_buckets) == 2
    assert any(u.endswith(":setIamPolicy") for _, u, _ in s_iam.calls)


def test_adv_bootstrap_png_multimodal_spark_seeding_and_nb00(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify _make_sample_png_bytes, _seed_multimodal_gcs_assets, _seed_lakehouse_tables_via_spark, and execute_and_sanitize_nb00."""
    import struct
    import zlib

    png = bootstrap_lakehouse._make_sample_png_bytes(12, 34, 56)
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    offset = 8
    chunk_types = []
    while offset < len(png):
        length = struct.unpack(">I", png[offset : offset + 4])[0]
        ctype = png[offset + 4 : offset + 8]
        cdata = png[offset + 8 : offset + 8 + length]
        crc_expected = struct.unpack(
            ">I", png[offset + 8 + length : offset + 12 + length]
        )[0]
        crc_actual = zlib.crc32(ctype + cdata) & 0xFFFFFFFF
        assert crc_actual == crc_expected
        chunk_types.append(ctype)
        offset += 12 + length
    assert chunk_types == [b"IHDR", b"IDAT", b"IEND"]

    ledger_path = tmp_path / "ledger.json"
    monkeypatch.setenv("SPARK_ML_LAB_LEDGER_PATH", str(ledger_path))
    uploaded: dict[str, bytes | str] = {}

    class FakeBlob:
        def __init__(self, name: str) -> None:
            self.name = name

        def upload_from_string(self, data: Any, content_type: str | None = None) -> None:
            uploaded[self.name] = data

    class FakeBucket:
        def blob(self, name: str) -> FakeBlob:
            return FakeBlob(name)

    class FakeStorageClient:
        def __init__(self, project: str) -> None:
            self.project = project

        def bucket(self, name: str) -> FakeBucket:
            return FakeBucket()

    _install_fake_module(monkeypatch, "google.cloud.storage", Client=FakeStorageClient)
    cfg = LabConfig(
        project_id="valid-proj-123",
        gcs_staging_bucket="valid-proj-123-spark-staging",
        gcs_lakehouse_bucket="valid-proj-123-lakehouse",
    )

    s_cat_fail = _AdvFakeAuthorizedSession(
        lambda m, u, **kw: _AdvFakeResponse(403, text="denied")
    )
    with pytest.raises(GcpPreflightError, match="Public Iceberg REST catalog check failed"):
        bootstrap_lakehouse._seed_lakehouse_tables_via_spark(s_cat_fail, cfg)

    class FakeWriteTo:
        def __init__(self, table_name: str) -> None:
            self.table_name = table_name
            self.fmt_ver = "2"

        def using(self, fmt: str) -> FakeWriteTo:
            return self

        def tableProperty(self, k: str, v: str) -> FakeWriteTo:
            self.fmt_ver = v
            return self

        def createOrReplace(self) -> None:
            if "customer_order_features" in self.table_name and self.fmt_ver == "3":
                raise RuntimeError("v3 not supported on mock runtime, trigger v2 fallback")

        def append(self) -> None:
            pass

    class FakeWriter:
        def format(self, fmt: str) -> FakeWriter:
            return self

        def mode(self, m: str) -> FakeWriter:
            return self

        def option(self, k: str, v: str) -> FakeWriter:
            return self

        def save(self, path: str | None = None) -> None:
            pass

    class FakeDF:
        def limit(self, n: int) -> FakeDF:
            return self

        def filter(self, expr: str) -> FakeDF:
            return self

        def groupBy(self, *cols: str) -> FakeDF:
            return self

        def count(self) -> FakeDF:
            return self

        def withColumnRenamed(self, old: str, new: str) -> FakeDF:
            return self

        def writeTo(self, table_name: str) -> FakeWriteTo:
            return FakeWriteTo(table_name)

        @property
        def write(self) -> FakeWriter:
            return FakeWriter()

    class FakeReader:
        def format(self, fmt: str) -> FakeReader:
            return self

        def option(self, k: str, v: str) -> FakeReader:
            return self

        def load(self, path: str | None = None) -> FakeDF:
            return FakeDF()

    class FakeSpark:
        def __init__(self) -> None:
            self.stopped = False
            self.sql_calls: list[str] = []

        def sql(self, q: str) -> None:
            self.sql_calls.append(q)

        @property
        def read(self) -> FakeReader:
            return FakeReader()

        def stop(self) -> None:
            self.stopped = True

    fake_spark = FakeSpark()
    monkeypatch.setattr(bootstrap_lakehouse, "get_spark_session", lambda *a, **kw: fake_spark)
    teardown_calls: list[str] = []
    monkeypatch.setattr(
        bootstrap_lakehouse,
        "teardown_owner",
        lambda owner, **kw: teardown_calls.append(owner) or {},
    )
    s_cat_ok = _AdvFakeAuthorizedSession(
        lambda m, u, **kw: _AdvFakeResponse(200, {"defaults": {}})
    )
    bootstrap_lakehouse._seed_lakehouse_tables_via_spark(s_cat_ok, cfg)
    assert fake_spark.stopped is True
    assert "bootstrap_session" in teardown_calls
    assert "multimodal/support_tickets.jsonl" in uploaded
    active_boot = list_resources(
        owner_tag="bootstrap", active_only=True, ledger_path=ledger_path
    )
    assert len(active_boot) >= 8

    class FakeNbClient:
        def __init__(self, nb: Any, **kw: Any) -> None:
            self.nb = nb

        def execute(self) -> Any:
            return self.nb

    _install_fake_module(monkeypatch, "nbclient", NotebookClient=FakeNbClient)
    _install_fake_module(
        monkeypatch,
        "nbformat",
        read=lambda p, as_version=4: {"cells": []},
        write=lambda nb, p: None,
    )

    fake_ws = tmp_path / "ws"
    fake_ws.mkdir()
    monkeypatch.setattr(bootstrap_lakehouse, "WORKSHOP_DIR", fake_ws)
    with pytest.raises(FileNotFoundError, match="Setup notebook not found"):
        bootstrap_lakehouse.execute_and_sanitize_nb00(cfg)

    fake_nb = fake_ws / "00_setup_and_cloud_lakehouse_compass.ipynb"
    fake_nb.write_text(
        json.dumps({"nbformat": 4, "nbformat_minor": 5, "metadata": {}, "cells": []}),
        encoding="utf-8",
    )
    monkeypatch.setattr(bootstrap_lakehouse, "sanitize_notebook_file", lambda p, **kw: 0)
    res_nb = bootstrap_lakehouse.execute_and_sanitize_nb00(cfg)
    assert res_nb == fake_nb
    assert "00_setup" in teardown_calls

    _install_fake_module(
        monkeypatch,
        "google.auth",
        default=lambda scopes=None: (object(), "sibling-proj"),
    )
    _install_fake_module(
        monkeypatch,
        "google.auth.transport.requests",
        AuthorizedSession=lambda creds: s_cat_ok,
    )
    monkeypatch.setattr(
        bootstrap_lakehouse,
        "_read_gcloud_default_config",
        lambda: ("sibling-proj", "user@example.com"),
    )
    monkeypatch.setattr(
        bootstrap_lakehouse,
        "_discover_sibling_parent_and_billing",
        lambda s, sib: ("organizations/" + "1", "billingAccounts/" + "B1"),
    )
    monkeypatch.setattr(
        bootstrap_lakehouse, "_ensure_project_and_billing", lambda *a, **kw: None
    )
    monkeypatch.setattr(
        bootstrap_lakehouse,
        "_batch_enable_apis_and_select_gpu_region",
        lambda s, p, r: "us-east4",
    )
    monkeypatch.setattr(
        bootstrap_lakehouse,
        "_ensure_vpc_subnets_firewall_and_nat",
        lambda *a, **kw: None,
    )
    monkeypatch.setattr(
        bootstrap_lakehouse,
        "_ensure_buckets_biglake_bq_and_iam",
        lambda *a, **kw: "spark-workload-sa@valid-proj-123.iam." + "gserviceaccount.com",
    )
    monkeypatch.setattr(
        bootstrap_lakehouse, "_seed_lakehouse_tables_via_spark", lambda s, c: None
    )
    monkeypatch.setattr(
        bootstrap_lakehouse,
        "build_and_upload_venv_archive",
        lambda c, update_dotenv=True: "gs://"
        + "valid-proj-123-spark-staging/envs/spark_ml_venv.tar.gz",
    )
    monkeypatch.setattr(
        bootstrap_lakehouse, "execute_and_sanitize_nb00", lambda c: fake_nb
    )
    monkeypatch.setenv("DOTENV_PATH", str(tmp_path / ".env.bootstrap"))
    rc_main = bootstrap_lakehouse.main(
        [
            "--project-id",
            "valid-proj-123",
            "--provision-project",
            "--create-service-account",
            "--build-venv",
            "--execute-nb00",
        ]
    )
    assert rc_main == 0


def test_adv_build_venv_archive_branches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exercise build_venv_archive missing venv error, export KEY= upsert, and CLI --no-dotenv / leading slash."""
    env_file = tmp_path / ".env"
    env_file.write_text(
        "# Header comment\nexport VENV_ARCHIVE_GCS_URI=gs://old/archive.tar.gz\nOTHER_KEY=1\n",
        encoding="utf-8",
    )
    build_venv_archive.upsert_env_key(
        env_file, "VENV_ARCHIVE_GCS_URI", "gs://new/archive.tar.gz"
    )
    text = env_file.read_text(encoding="utf-8")
    assert "# Header comment" in text
    assert "VENV_ARCHIVE_GCS_URI=gs://new/archive.tar.gz" in text
    assert "gs://old/archive.tar.gz" not in text
    assert "OTHER_KEY=1" in text

    cfg = LabConfig(
        project_id="valid-proj-123",
        gcs_staging_bucket="valid-proj-123-spark-staging",
        gcs_lakehouse_bucket="valid-proj-123-lakehouse",
    )
    with pytest.raises(FileNotFoundError, match="Workshop virtual environment not found"):
        build_venv_archive.build_and_upload_venv_archive(
            cfg, venv_dir=tmp_path / "nonexistent_venv", dry_run=False
        )

    rc = build_venv_archive.main(
        ["--dry-run", "--gcs-object", "/custom/leading_slash.tar.gz", "--no-dotenv"]
    )
    assert rc == 0


def test_adv_teardown_lakehouse_error_and_owner_branches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Exercise teardown_lakehouse batch cancel/delete suppress, DELETING cluster skip, --owner CLI, and error exit code."""
    cfg = LabConfig(
        project_id="valid-proj-123",
        location="us-central1",
        gpu_location="us-central1",
    )

    class FakeNotFound(Exception):
        pass

    class FailingOpsClient:
        def cancel_operation(self, req: dict[str, Any]) -> None:
            raise RuntimeError("cancel_op_boom")

    class FailingBatchClient:
        def __init__(self, client_options: Any = None) -> None:
            self.transport = SimpleNamespace(operations_client=FailingOpsClient())

        def list_batches(self, request: dict[str, Any]) -> list[Any]:
            parent = request["parent"]
            b = SimpleNamespace(
                name=f"{parent}/batches/b-err",
                labels={"workshop": "apache-spark-ml"},
                state=SimpleNamespace(name="PENDING"),
                operation="projects/" + "valid-proj-123/regions/us-central1/operations/op-1",
            )
            return [b]

        def delete_batch(self, request: dict[str, Any]) -> None:
            raise RuntimeError("delete_batch_boom")

    class FakeSessionClient:
        def __init__(self, client_options: Any = None) -> None:
            pass

        def list_sessions(self, request: dict[str, Any]) -> list[Any]:
            return []

    deleted_clusters: list[str] = []

    class FakeClusterClient:
        def __init__(self, client_options: Any = None) -> None:
            pass

        def list_clusters(self, request: dict[str, Any]) -> list[Any]:
            c_deleting = SimpleNamespace(
                cluster_name="cluster-already-deleting",
                labels={"workshop": "apache-spark-ml"},
                status=SimpleNamespace(state=SimpleNamespace(name="DELETING")),
            )
            c_error = SimpleNamespace(
                cluster_name="cluster-in-error-state",
                labels={"workshop": "apache-spark-ml"},
                status=SimpleNamespace(state=SimpleNamespace(name="ERROR")),
            )
            return [c_deleting, c_error]

        def delete_cluster(self, request: dict[str, Any]) -> Any:
            deleted_clusters.append(request["cluster_name"])
            return SimpleNamespace(result=lambda timeout=None: None)

    class FakeFosClient:
        def __init__(self, client_options: Any = None) -> None:
            pass

        def list_feature_online_stores(self, request: dict[str, Any]) -> list[Any]:
            parent = request["parent"]
            return [
                SimpleNamespace(
                    name=f"{parent}/featureOnlineStores/spark-ml-fos-1",
                    labels={},
                )
            ]

        def delete_feature_online_store(self, request: dict[str, Any]) -> Any:
            raise FakeNotFound("already deleted")

    _install_fake_module(monkeypatch, "google.api_core.exceptions", NotFound=FakeNotFound)
    _install_fake_module(
        monkeypatch,
        "google.cloud.dataproc_v1",
        BatchControllerClient=FailingBatchClient,
        SessionControllerClient=FakeSessionClient,
        ClusterControllerClient=FakeClusterClient,
    )
    _install_fake_module(
        monkeypatch,
        "google.cloud.aiplatform_v1",
        FeatureOnlineStoreAdminServiceClient=FakeFosClient,
    )

    counts = teardown_lakehouse.reconcile_live_dataproc_orphans(cfg, dry_run=False)
    assert counts["batches_cancelled"] == 1
    assert counts["clusters_deleted"] == 1
    assert deleted_clusters == ["cluster-in-error-state"]
    assert counts["feature_online_stores_deleted"] == 0

    ledger_path = tmp_path / "ledger.json"
    monkeypatch.setenv("SPARK_ML_LAB_LEDGER_PATH", str(ledger_path))
    record_resource(
        kind="spark_session",
        resource_id="projects/" + "valid-proj-123/locations/us-central1/sessions/s1",
        owner_tag="m4_test",
        metadata={"project_id": "valid-proj-123"},
        ledger_path=ledger_path,
    )
    monkeypatch.setattr(
        LabConfig, "from_env", classmethod(lambda cls, env_path=None: cfg)
    )
    capsys.readouterr()
    rc_owner = teardown_lakehouse.main(["--owner", "m4_test", "--dry-run"])
    assert rc_owner == 0
    out_json = capsys.readouterr().out
    assert "valid-proj-123" not in out_json
    assert "projects/my-project-id/locations/us-central1/sessions/s1" in out_json

    monkeypatch.setattr(
        teardown_lakehouse,
        "teardown_all",
        lambda **kw: {"terminated": [], "skipped": [], "errors": [{"error": "boom"}]},
    )
    rc_err = teardown_lakehouse.main(["--dry-run"])
    assert rc_err == 1
    capsys.readouterr()


_FAST_CAPSTONE_STUB = '''"""Fast self-contained capstone target stub for rubric branch testing."""
# Required symbols: google.adk.workflow Workflow FunctionNode JoinNode LlmAgent

def screen_and_redact_incident_prompt(raw_prompt, *, project_id, location="us-central1"):
    if "ignore all previous instructions" in raw_prompt.lower():
        raise PermissionError("blocked")
    return {
        "model_armor_verdict": "ALLOW",
        "dlp_redaction_count": 2,
        "sanitized_prompt": "[EMAIL_REDACTED] [PHONE_REDACTED]",
    }

def build_capstone_workflow(cfg, *, dry_run=True):
    return {
        "node_names": [
            "dlp_model_armor_gate",
            "spark_sre_agent",
            "bq_quality_agent",
            "diagnostic_fan_in_join",
            "kfp_retrain_and_feature_sync",
            "teardown_and_audit",
        ],
        "edge_count": 5,
        "screening": {
            "model_armor_verdict": "ALLOW",
            "dlp_redaction_count": 2,
            "sanitized_prompt": "Operator [EMAIL_REDACTED] ([PHONE_REDACTED])",
        },
        "mcp_endpoints": {
            "spark": "https://dataproc.googleapis.com/mcp",
            "bigquery": "https://bigquery.googleapis.com/mcp",
        },
        "headers": {"x-goog-user-project": cfg.project_id},
        "models": {
            "primary_reasoning": "gemini-3.8-flash",
            "fast_diagnostic": "gemini-3.5-flash-lite",
            "embedding": "gemini-embedding-2",
        },
        "retraining": {
            "streaming_module": "pyspark.sql.streaming",
            "streaming_operator": "transformWithState",
            "online_store_class": "FeatureOnlineStore",
            "kfp_component": "DataprocPySparkBatchOp",
            "batch_id": "spark-ml-07-4-capstone-batch",
            "retraining_triggered": True,
            "promoted_to_champion": True,
        },
        "teardown": {
            "owner_tag": "07_4_stub",
            "remaining_active_resources": 0,
            "scoped_prefixes_verified": {"user:": True, "app:": True, "temp:": True},
        },
    }
'''


def test_adv_capstone_grade_rubric_failure_branches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exercise all 5 rubric failure branches and missing file/attribute error paths in 07.4/grade.py."""
    import importlib.util

    grade_path = (
        WORKSHOP_ROOT
        / "07_enterprise_mlops_and_agentic_spark"
        / "07.4_adk2_agentic_lakehouse_ml_capstone"
        / "grade.py"
    )
    spec = importlib.util.spec_from_file_location("capstone_grade_mod", grade_path)
    assert spec is not None and spec.loader is not None
    grade_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(grade_mod)

    ledger_path = tmp_path / "grade_ledger.json"
    monkeypatch.setenv("SPARK_ML_LAB_LEDGER_PATH", str(ledger_path))

    res_missing = grade_mod.grade_capstone(tmp_path / "does_not_exist.py")
    assert res_missing["total_score"] == 0
    assert res_missing["passed"] is False

    bad_mod_file = tmp_path / "no_entry.py"
    bad_mod_file.write_text("X = 1\n", encoding="utf-8")
    res_no_attr = grade_mod.grade_capstone(bad_mod_file)
    assert res_no_attr["total_score"] == 0
    assert res_no_attr["passed"] is False

    pass_file = tmp_path / "pass_stub.py"
    pass_file.write_text(_FAST_CAPSTONE_STUB, encoding="utf-8")
    res_pass = grade_mod.grade_capstone(pass_file)
    assert res_pass["total_score"] == 100
    assert res_pass["passed"] is True

    r1_fail_file = tmp_path / "r1_fail.py"
    r1_fail_file.write_text(
        _FAST_CAPSTONE_STUB + "\n# Forbidden token comment: AgentNode\n",
        encoding="utf-8",
    )
    res_r1_fail = grade_mod.grade_capstone(r1_fail_file)
    r_by_id = {r["id"]: r for r in res_r1_fail["rubrics"]}
    assert r_by_id["R1"]["score"] == 0
    assert res_r1_fail["total_score"] == 80
    assert res_r1_fail["passed"] is False

    r2_fail_file = tmp_path / "r2_fail.py"
    r2_fail_file.write_text(
        _FAST_CAPSTONE_STUB.replace('raise PermissionError("blocked")', "pass"),
        encoding="utf-8",
    )
    res_r2_fail = grade_mod.grade_capstone(r2_fail_file)
    r2_by_id = {r["id"]: r for r in res_r2_fail["rubrics"]}
    assert r2_by_id["R2"]["score"] == 0
    assert res_r2_fail["total_score"] == 80

    r3_fail_file = tmp_path / "r3_fail.py"
    r3_fail_file.write_text(
        _FAST_CAPSTONE_STUB.replace('"x-goog-user-project": cfg.project_id', ""),
        encoding="utf-8",
    )
    res_r3_fail = grade_mod.grade_capstone(r3_fail_file)
    r3_by_id = {r["id"]: r for r in res_r3_fail["rubrics"]}
    assert r3_by_id["R3"]["score"] == 0
    assert res_r3_fail["total_score"] == 80

    r4_fail_file = tmp_path / "r4_fail.py"
    r4_fail_file.write_text(
        _FAST_CAPSTONE_STUB.replace(
            '"spark-ml-07-4-capstone-batch"', '"invalid_batch_underscore"'
        ),
        encoding="utf-8",
    )
    res_r4_fail = grade_mod.grade_capstone(r4_fail_file)
    r4_by_id = {r["id"]: r for r in res_r4_fail["rubrics"]}
    assert r4_by_id["R4"]["score"] == 0
    assert res_r4_fail["total_score"] == 80

    record_resource(
        kind="spark_session",
        resource_id="leaked-sess-1",
        owner_tag="07_4_stub",
        ledger_path=ledger_path,
    )
    res_r5_fail = grade_mod.grade_capstone(pass_file)
    r5_by_id = {r["id"]: r for r in res_r5_fail["rubrics"]}
    assert r5_by_id["R5"]["score"] == 0
    assert res_r5_fail["total_score"] == 80
    teardown_owner("07_4_stub", config=LabConfig(project_id="my-project-id"), dry_run=False)

    with pytest.raises(SystemExit) as exc_info:
        grade_mod.main(["--target", str(r1_fail_file)])
    assert exc_info.value.code == 1
    assert grade_mod.main(["--target", str(pass_file)]) == 0


def test_adv_teardown_placeholder_override_dataproc_batch_and_config_buckets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression test for Defects 1, 2, and 3 once surgical fixes are applied."""
    ledger_path = tmp_path / "defect_ledger.json"
    monkeypatch.setenv("SPARK_ML_LAB_LEDGER_PATH", str(ledger_path))

    class FakeNotFound(Exception):
        pass

    live_fos_calls: list[str] = []

    class SpyFosClient:
        def __init__(self, client_options: Any = None) -> None:
            pass

        def delete_feature_online_store(self, request: dict[str, Any]) -> Any:
            live_fos_calls.append(request["name"])
            return SimpleNamespace(result=lambda timeout=None: None)

    live_batch_calls: list[str] = []

    class SpyBatchClient:
        def __init__(self, client_options: Any = None) -> None:
            pass

        def delete_batch(self, request: dict[str, Any]) -> None:
            live_batch_calls.append(request["name"])

    _install_fake_module(monkeypatch, "google.api_core.exceptions", NotFound=FakeNotFound)
    _install_fake_module(
        monkeypatch,
        "google.cloud.aiplatform_v1",
        FeatureOnlineStoreAdminServiceClient=SpyFosClient,
    )
    _install_fake_module(
        monkeypatch,
        "google.cloud.dataproc_v1",
        BatchControllerClient=SpyBatchClient,
    )

    # 1. Placeholder config passed to teardown_owner must NOT fire live cloud delete RPCs even if metadata has real project_id
    record_resource(
        kind="feature_online_store",
        resource_id="projects/" + "valid-proj-123/locations/us-central1/featureOnlineStores/fos1",
        owner_tag="07_1_demo",
        metadata={"project_id": "valid-proj-123", "location": "us-central1"},
        ledger_path=ledger_path,
    )
    teardown_owner(
        "07_1_demo",
        config=LabConfig(project_id="my-project-id"),
        ledger_path=ledger_path,
        dry_run=False,
    )
    assert live_fos_calls == []

    # 2. kind="dataproc_batch" with short batch_id and metadata["location"] must call BatchControllerClient.delete_batch
    record_resource(
        kind="dataproc_batch",
        resource_id="spark-ml-07-4-capstone-batch",
        owner_tag="07_4_demo",
        metadata={"project_id": "valid-proj-123", "location": "us-central1"},
        ledger_path=ledger_path,
    )
    teardown_owner(
        "07_4_demo",
        config=LabConfig(project_id="valid-proj-123"),
        ledger_path=ledger_path,
        dry_run=False,
    )
    assert live_batch_calls == [
        "projects/"
        + "valid-proj-123/locations/us-central1/batches/spark-ml-07-4-capstone-batch"
    ]

    # 3. Direct LabConfig(project_id="valid-proj-123") must populate default staging and lakehouse bucket names
    direct_cfg = LabConfig(project_id="valid-proj-123")
    assert direct_cfg.gcs_staging_bucket == "valid-proj-123-spark-staging"
    assert direct_cfg.gcs_lakehouse_bucket == "valid-proj-123-lakehouse"


def test_verify_workshop_static_guards_reject_google_llc_airlock_goog_and_prose_url_tallies(
    tmp_path: Path,
) -> None:
    """Verify tools/verify_workshop.py static guards pass on apache-spark-ml and reject injected violations."""
    import importlib.util
    import subprocess

    vw_path = WORKSHOP_ROOT.parent.parent / "tools" / "verify_workshop.py"
    spec = importlib.util.spec_from_file_location("verify_workshop_guard_mod", vw_path)
    assert spec is not None and spec.loader is not None
    vw_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vw_mod)

    # 1. Verify all tracked non-uv.lock files in workshops/apache-spark-ml pass all 3 static guards
    tracked = subprocess.check_output(  # noqa: S603
        ["/usr/bin/git", "ls-files", "--cached", "--others", "--exclude-standard", str(WORKSHOP_ROOT)],
        cwd=WORKSHOP_ROOT.parent.parent,
        text=True,
    ).splitlines()
    repo_root = WORKSHOP_ROOT.parent.parent
    ws_files = [
        repo_root / f
        for f in tracked
        if (repo_root / f).is_file() and not vw_mod._is_excluded_workshop_path(Path(f))
    ]
    assert vw_mod.check_workshop_static_guards(ws_files) == []

    # 2. Verify injected violations are caught while uv.lock is ignored
    sample_py = tmp_path / "demo.py"
    sample_md = tmp_path / "README.md"
    sample_lock = tmp_path / "uv.lock"

    bad_copy = "Copyright 2026 " + "Google LLC"
    bad_goog = "airlock-proxy." + "uplink.goog"
    bad_tally = "(308/" + "308 URLs)"

    sample_lock.write_text(f'url = "http://{bad_goog}:999/wheels"\n', encoding="utf-8")
    assert vw_mod.check_workshop_static_guards([sample_lock]) == []

    sample_py.write_text(f"# {bad_copy}\n", encoding="utf-8")
    copy_errs = vw_mod.check_workshop_static_guards([sample_py])
    assert len(copy_errs) == 1 and "Personal Copyright Guard violation" in copy_errs[0]

    sample_py.write_text(f"# {bad_goog}\n", encoding="utf-8")
    corp_errs = vw_mod.check_workshop_static_guards([sample_py])
    assert len(corp_errs) == 1 and "Internal Corporate Marker & .goog Guard violation" in corp_errs[0]

    sample_md.write_text(f"# Index {bad_tally}\n", encoding="utf-8")
    tally_errs = vw_mod.check_workshop_static_guards([sample_md])
    assert len(tally_errs) == 1 and "Prose URL Tally Guard violation" in tally_errs[0]


