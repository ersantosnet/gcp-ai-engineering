# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Fast offline unit, contract, and adversarial security tests for `lakehouse_lab/` and `infra/`.

Every negative-guard, retired-model, corporate-marker, and synthetic-secret needle is
assembled dynamically so static repository scanners report zero self-triggers.
"""

from __future__ import annotations

import concurrent.futures
import importlib
import json
import sys
import time
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from google.api_core.exceptions import NotFound
from google.auth.exceptions import DefaultCredentialsError, RefreshError
from google.cloud import dlp_v2, modelarmor_v1
from pydantic import BaseModel, ValidationError

WORKSHOP_ROOT: Path = Path(__file__).resolve().parent.parent
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from infra import bootstrap_lakehouse, teardown_lakehouse  # noqa: E402
from lakehouse_lab import (  # noqa: E402
    WORKSHOP_ROOT as PKG_WORKSHOP_ROOT,
)
from lakehouse_lab import (  # noqa: E402
    __version__,
    catalog_ops,
    cli,
    config,
    ledger,
    medallion_model,
    preflight,
    pricing,
    safety,
    sanitizer,
    schemas,
    sql_guard,
    sql_runner,
    teardown,
)

# ---------------------------------------------------------------------------
# Local Recording Spies (strictly non-banned class names, zero network I/O)
# ---------------------------------------------------------------------------


class OfflineCredentials:
    """Minimal credential double for offline preflight and bootstrap spy tests."""

    def __init__(
        self,
        *,
        valid: bool = True,
        expired: bool = False,
        token: str = "",
        refresh_exc: Exception | None = None,
    ) -> None:
        self.valid = valid
        self.expired = expired
        self.token = token
        self._refresh_exc = refresh_exc
        self.refresh_calls = 0

    def refresh(self, _request: Any) -> None:
        self.refresh_calls += 1
        if self._refresh_exc is not None:
            raise self._refresh_exc
        self.valid = True
        self.expired = False


class RecordingHttpResponse:
    """Lightweight HTTP response record used by `RecordingHttpSession`."""

    def __init__(
        self,
        status_code: int = 200,
        payload: dict[str, Any] | None = None,
        text: str = "",
    ) -> None:
        self.status_code = status_code
        self._payload = payload if payload is not None else {}
        self.text = text or json.dumps(self._payload)

    def json(self) -> dict[str, Any]:
        return dict(self._payload)

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}: {self.text}")


class RecordingHttpSession:
    """In-memory REST session spy capturing method, URL, headers, params, and body."""

    def __init__(
        self,
        *,
        get_status: int = 200,
        get_payload: dict[str, Any] | None = None,
        get_text: str = "",
        post_status: int = 201,
        post_payload: dict[str, Any] | None = None,
        delete_status: int = 200,
        raise_on_get: Exception | None = None,
        events: list[tuple[str, str]] | None = None,
    ) -> None:
        self.get_status = get_status
        self.get_payload = get_payload
        self.get_text = get_text
        self.post_status = post_status
        self.post_payload = post_payload
        self.delete_status = delete_status
        self.raise_on_get = raise_on_get
        self.events = events if events is not None else []
        self.calls: list[dict[str, Any]] = []

    def get(
        self,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        timeout: float | None = None,
        **_kwargs: Any,
    ) -> RecordingHttpResponse:
        self.calls.append({"method": "GET", "url": url, "headers": dict(headers or {}), "timeout": timeout})
        if self.raise_on_get is not None:
            raise self.raise_on_get
        return RecordingHttpResponse(self.get_status, self.get_payload, self.get_text)

    def post(
        self,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        params: Mapping[str, Any] | None = None,
        json: Any = None,
        timeout: float | None = None,
        **_kwargs: Any,
    ) -> RecordingHttpResponse:
        self.calls.append(
            {
                "method": "POST",
                "url": url,
                "headers": dict(headers or {}),
                "params": dict(params or {}),
                "json": json,
                "timeout": timeout,
            }
        )
        return RecordingHttpResponse(self.post_status, self.post_payload or {"ok": True})

    def delete(
        self,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        timeout: float | None = None,
        **_kwargs: Any,
    ) -> RecordingHttpResponse:
        self.calls.append(
            {"method": "DELETE", "url": url, "headers": dict(headers or {}), "timeout": timeout}
        )
        self.events.append(("rest_delete", url))
        return RecordingHttpResponse(self.delete_status)


class RecordingBqJob:
    """In-memory BigQuery job spy exposing bytes processed and row iteration."""

    def __init__(self, *, total_bytes_processed: int = 4_096, rows: list[Any] | None = None) -> None:
        self.total_bytes_processed = total_bytes_processed
        self._rows = list(rows) if rows is not None else [{"ok": 1}]

    def result(self) -> list[Any]:
        return list(self._rows)


class RecordingBqSpy:
    """In-memory BigQuery client spy recording queries and reverse-order deletions."""

    def __init__(
        self,
        *,
        job: RecordingBqJob | None = None,
        events: list[tuple[str, str]] | None = None,
        fail_on_id: str | None = None,
        not_found_on_id: str | None = None,
    ) -> None:
        self._job = job or RecordingBqJob()
        self.events = events if events is not None else []
        self.fail_on_id = fail_on_id
        self.not_found_on_id = not_found_on_id
        self.queries: list[dict[str, Any]] = []

    def query(
        self,
        sql: str,
        *,
        job_config: Any = None,
        location: str | None = None,
    ) -> RecordingBqJob:
        self.queries.append({"sql": sql, "job_config": job_config, "location": location})
        return self._job

    def _handle_delete(self, kind: str, resource_id: str) -> None:
        if resource_id == self.fail_on_id:
            raise RuntimeError(f"permission denied for acme-lakehouse-prod {resource_id}")
        if resource_id == self.not_found_on_id:
            raise NotFound(f"missing {resource_id}")
        self.events.append((kind, resource_id))

    def delete_routine(self, resource_id: str, *, not_found_ok: bool = True) -> None:
        assert not_found_ok is True
        self._handle_delete("bq_routine", resource_id)

    def delete_model(self, resource_id: str, *, not_found_ok: bool = True) -> None:
        assert not_found_ok is True
        self._handle_delete("bq_model", resource_id)

    def delete_table(self, resource_id: str, *, not_found_ok: bool = True) -> None:
        assert not_found_ok is True
        self._handle_delete("bq_table", resource_id)

    def delete_dataset(
        self,
        resource_id: str,
        *,
        delete_contents: bool = False,
        not_found_ok: bool = True,
    ) -> None:
        assert delete_contents is True and not_found_ok is True
        self._handle_delete("bq_dataset", resource_id)


class RecordingGcsBlob:
    """In-memory GCS blob spy recording object deletions."""

    def __init__(self, uri: str, events: list[tuple[str, str]], *, not_found: bool = False) -> None:
        self.uri = uri
        self.events = events
        self.not_found = not_found

    def delete(self) -> None:
        if self.not_found:
            raise NotFound(f"blob not found: {self.uri}")
        self.events.append(("gcs_delete", self.uri))


class RecordingGcsBucket:
    """In-memory GCS bucket spy producing `RecordingGcsBlob` handles."""

    def __init__(self, name: str, events: list[tuple[str, str]]) -> None:
        self.name = name
        self.events = events

    def blob(self, path: str) -> RecordingGcsBlob:
        return RecordingGcsBlob(f"gs://{self.name}/{path}", self.events)


class RecordingGcsSpy:
    """In-memory GCS client spy recording blob and prefix deletions."""

    def __init__(
        self,
        *,
        events: list[tuple[str, str]] | None = None,
        prefix_blobs: Mapping[str, list[str]] | None = None,
    ) -> None:
        self.events = events if events is not None else []
        self.prefix_blobs = dict(prefix_blobs or {})

    def bucket(self, name: str) -> RecordingGcsBucket:
        return RecordingGcsBucket(name, self.events)

    def list_blobs(self, bucket_name: str, *, prefix: str | None = None) -> list[RecordingGcsBlob]:
        key = f"{bucket_name}/{prefix or ''}"
        return [
            RecordingGcsBlob(f"gs://{bucket_name}/{obj}", self.events)
            for obj in self.prefix_blobs.get(key, [])
        ]


class RecordingCatalogSpy:
    """In-memory Knowledge Catalog GAPIC client spy."""

    def __init__(
        self,
        *,
        entry: Any | None = None,
        events: list[tuple[str, str]] | None = None,
    ) -> None:
        self.entry = entry
        self.events = events if events is not None else []
        self.requested_names: list[str] = []

    def get_entry(self, *, name: str) -> Any:
        self.requested_names.append(name)
        if self.entry is not None:
            return self.entry
        return SimpleNamespace(name=name, fully_qualified_name="bigquery:ok", entry_type="table")

    def delete_entry(self, *, name: str) -> None:
        self.events.append(("dataplex_entry", name))


class NonceDlpSpy:
    """Stateful Cloud DLP v2 GAPIC spy verifying invocation order and template lifecycle."""

    def __init__(
        self,
        call_log: list[tuple[str, str]],
        *,
        replacements: Mapping[str, str] | None = None,
        fail_first_with: Exception | None = None,
        fail_all_with: Exception | None = None,
        template_exists: bool = False,
    ) -> None:
        self.call_log = call_log
        self.replacements = dict(replacements or {})
        self.fail_first_with = fail_first_with
        self.fail_all_with = fail_all_with
        self.template_exists = template_exists
        self.requests: list[Any] = []
        self.created_templates: list[str] = []

    def deidentify_content(self, request: Any = None, **_kwargs: Any) -> Any:
        self.requests.append(request)
        raw = (
            str(request.get("item", {}).get("value", ""))
            if isinstance(request, Mapping)
            else str(getattr(getattr(request, "item", None), "value", ""))
        )
        self.call_log.append(("dlp", raw))
        if self.fail_all_with is not None:
            raise self.fail_all_with
        if self.fail_first_with is not None and len(self.requests) == 1:
            raise self.fail_first_with

        redacted = raw
        results: list[Any] = []
        for needle, token in self.replacements.items():
            hits = redacted.count(needle)
            if hits:
                redacted = redacted.replace(needle, token)
                results.append(dlp_v2.TransformationSummary.SummaryResult(count=hits))
        summaries = [dlp_v2.TransformationSummary(results=results)] if results else []
        return dlp_v2.DeidentifyContentResponse(
            item=dlp_v2.ContentItem(value=redacted),
            overview=dlp_v2.TransformationOverview(transformation_summaries=summaries),
        )

    def get_deidentify_template(self, *, request: Mapping[str, Any]) -> dict[str, Any]:
        if not self.template_exists:
            raise NotFound(f"missing {request['name']}")
        return {"name": request["name"]}

    def create_deidentify_template(self, *, request: Mapping[str, Any]) -> dict[str, Any]:
        name = f"{request['parent']}/deidentifyTemplates/{request['template_id']}"
        self.created_templates.append(name)
        self.template_exists = True
        return {"name": name}

    def delete_deidentify_template(self, *, request: Mapping[str, Any]) -> None:
        self.call_log.append(("dlp_template", str(request["name"])))


class ModelArmorSpy:
    """Stateful Regional Model Armor spy rejecting any project floor-setting calls."""

    def __init__(
        self,
        call_log: list[tuple[str, str]],
        *,
        match_state: Any | None = None,
        custom_response: Any | None = None,
        raise_exc: Exception | None = None,
        template_exists: bool = False,
    ) -> None:
        self.call_log = call_log
        self.match_state = (
            match_state
            if match_state is not None
            else modelarmor_v1.FilterMatchState.NO_MATCH_FOUND
        )
        self.custom_response = custom_response
        self.raise_exc = raise_exc
        self.template_exists = template_exists
        self.created_templates: list[str] = []
        self.floor_setting_calls = 0

    def _read_text(self, request: Any, field: str) -> str:
        if isinstance(request, Mapping):
            return str(request.get(field, {}).get("text", ""))
        return str(getattr(getattr(request, field, None), "text", ""))

    def sanitize_user_prompt(self, request: Any = None, **_kwargs: Any) -> Any:
        self.call_log.append(("model_armor", self._read_text(request, "user_prompt_data")))
        if self.raise_exc is not None:
            raise self.raise_exc
        if self.custom_response is not None:
            return self.custom_response
        return modelarmor_v1.SanitizeUserPromptResponse(
            sanitization_result=modelarmor_v1.SanitizationResult(
                filter_match_state=self.match_state
            )
        )

    def sanitize_model_response(self, request: Any = None, **_kwargs: Any) -> Any:
        self.call_log.append(("model_armor", self._read_text(request, "model_response_data")))
        if self.raise_exc is not None:
            raise self.raise_exc
        if self.custom_response is not None:
            return self.custom_response
        return modelarmor_v1.SanitizeModelResponseResponse(
            sanitization_result=modelarmor_v1.SanitizationResult(
                filter_match_state=self.match_state
            )
        )

    def get_template(self, *, request: Mapping[str, Any]) -> dict[str, Any]:
        if not self.template_exists:
            raise NotFound(f"missing {request['name']}")
        return {"name": request["name"]}

    def create_template(
        self,
        *,
        parent: str,
        template_id: str,
        template: Any,
    ) -> dict[str, Any]:
        assert template is not None
        name = f"{parent}/templates/{template_id}"
        self.created_templates.append(name)
        self.template_exists = True
        return {"name": name}

    def delete_template(self, *, request: Mapping[str, Any]) -> None:
        self.call_log.append(("model_armor_template", str(request["name"])))

    def update_floor_setting(self, *_args: Any, **_kwargs: Any) -> None:
        self.floor_setting_calls += 1
        raise AssertionError("Project-wide Model Armor floor settings must never be modified")


# ---------------------------------------------------------------------------
# 1. Package & `config.py`
# ---------------------------------------------------------------------------


def test_package_metadata_and_canonical_config_constants() -> None:
    assert __version__ == "1.0.0"
    assert PKG_WORKSHOP_ROOT == WORKSHOP_ROOT
    assert config.MIN_BYTES_BILLED == 52_428_800
    assert config.DEFAULT_MAX_BYTES_BILLED == 104_857_600
    assert config.BIGQUERY_PER_TABLE_MIN_BYTES == 10_485_760
    assert config.DEFAULT_STUDIO_PORT == 8092
    assert config.LAKEHOUSE_STUDIO_PORT == 8092
    assert config.DEFAULT_LOCATION == "global"
    assert config.DEFAULT_RESOURCE_REGION == "us-central1"
    assert config.DEFAULT_BQ_LOCATION == "us-central1"
    assert config.PUBLIC_LAKEHOUSE_LOCATION == "US"
    assert len(config.REGIONAL_ICEBERG_REST_REGIONS) >= 22
    assert "us-central1" in config.REGIONAL_ICEBERG_REST_REGIONS
    assert config.PUBLIC_DATASET_WAREHOUSES == {
        "lakehouse_public_data": "gs://lakehouse-public-data",
        "nyc_taxi_iceberg": "gs://biglake-public-nyc-taxi-iceberg",
    }
    assert {
        "gemini-3.8-flash",
        "gemini-3.5-flash-lite",
        "gemini-4-argon",
        "gemini-embedding-2",
    } <= config.GLOBAL_ENDPOINT_MODELS
    assert "gemini-3.8-live" in config.REGIONAL_ENDPOINT_MODELS


def test_config_helpers_placeholder_mask_dotenv_and_routing(tmp_path: Path) -> None:
    assert config.is_placeholder_project(None) is True
    assert config.is_placeholder_project("") is True
    assert config.is_placeholder_project("my-project-id") is True
    assert config.is_placeholder_project("<your-project-id>") is True
    assert config.is_placeholder_project("[your-project-id]") is True
    assert config.is_placeholder_project("acme-lakehouse-prod") is False

    assert config.mask_identifier("") == ""
    assert config.mask_identifier("my-project-id") == "my-project-id"
    assert config.mask_identifier("abc12") == "***"
    assert config.mask_identifier("acme-lakehouse-prod") == "acm***od"

    example_file = tmp_path / ".env.example"
    example_file.write_text("GOOGLE_CLOUD_PROJECT=acme-lakehouse-prod\n", encoding="utf-8")
    assert config.load_dotenv_file(env_path=example_file) == {}

    env_file = tmp_path / ".env"
    env_file.write_text(
        "# comment\n"
        "export GOOGLE_CLOUD_PROJECT='acme-lakehouse-prod'\n"
        'GCS_BUCKET="my-project-id-lakehouse-ws"\n'
        "GOOGLE_CLOUD_REGION=europe-west4\n",
        encoding="utf-8",
    )
    filtered = config.load_dotenv_file(env_path=env_file)
    assert filtered == {
        "GOOGLE_CLOUD_PROJECT": "acme-lakehouse-prod",
        "GOOGLE_CLOUD_REGION": "europe-west4",
    }
    raw = config.load_dotenv_file(env_path=env_file, include_placeholders=True)
    assert raw["GCS_BUCKET"] == "my-project-id-lakehouse-ws"

    assert (
        config.resolve_model_location("projects/p/locations/us/publishers/google/models/gemini-3.8-flash", default_region="europe-west1")
        == "global"
    )
    assert config.resolve_model_location("models/gemini-4-argon", default_region="us-east1") == "global"
    assert config.resolve_model_location("gemini-3.8-live", default_region="global") == "us-central1"
    assert config.resolve_model_location("gemini-3.8-live", default_region="europe-west4") == "europe-west4"

    assert (
        config.build_regional_rest_endpoint("europe-west4")
        == "https://biglake.europe-west4.rep.googleapis.com/iceberg/v1/restcatalog"
    )
    for bad_region in ("", "global", "US", "us_central1", "https://evil.example"):
        with pytest.raises(ValueError):
            config.build_regional_rest_endpoint(bad_region)


def test_lakehouse_config_validation_normalization_and_from_env(tmp_path: Path) -> None:
    cfg = config.LakehouseConfig(
        project_id="acme-lakehouse-prod",
        location="global",
        region="global",
        bq_location="",
        gcs_bucket="gs://custom-lakehouse-bucket/",
    )
    assert cfg.is_valid_project is True
    assert cfg.region == "us-central1"
    assert cfg.bq_location == "us-central1"
    assert cfg.gcs_bucket == "custom-lakehouse-bucket"
    assert cfg.iceberg_warehouse_uri == "gs://custom-lakehouse-bucket"
    assert cfg.connection_fqn == "acme-lakehouse-prod.us-central1.lakehouse_conn"
    assert cfg.dataset_fqn == "acme-lakehouse-prod.lakehouse_workshop"
    assert cfg.dlp_template_name.endswith("/deidentifyTemplates/lakehouse-workshop-dlp-deid")
    assert cfg.model_armor_template_name.endswith("/templates/lakehouse-workshop-ma-guard")

    default_cfg = config.LakehouseConfig(project_id="your-project-id")
    assert default_cfg.is_valid_project is False
    assert default_cfg.gcs_bucket == "my-project-id-lakehouse-ws"

    reg_cfg = config.LakehouseConfig(
        project_id="acme-lakehouse-prod",
        location="us-east4",
        region="global",
    )
    assert reg_cfg.region == "us-east4"

    for bad_kwargs in (
        {"max_bytes_billed": config.MIN_BYTES_BILLED - 1},
        {"max_bytes_billed": True},
        {"studio_port": 80},
        {"studio_port": 70_000},
        {"studio_port": False},
    ):
        with pytest.raises(ValueError):
            config.LakehouseConfig(project_id="acme-lakehouse-prod", **bad_kwargs)  # type: ignore[arg-type]

    env_file = tmp_path / ".env"
    env_file.write_text(
        "GOOGLE_CLOUD_PROJECT=acme-from-dotenv\nGOOGLE_CLOUD_REGION=europe-west1\n",
        encoding="utf-8",
    )
    loaded = config.LakehouseConfig.from_env(
        environ={"GOOGLE_CLOUD_PROJECT": "acme-from-env", "GOOGLE_CLOUD_LOCATION": "global"},
        env_path=env_file,
    )
    assert loaded.project_id == "acme-from-env"
    assert loaded.region == "europe-west1"

    with pytest.raises(ValueError):
        config.LakehouseConfig.from_env(
            environ={"BQ_MAX_BYTES_BILLED": "9" * 40},
            env_path=tmp_path / "missing.env",
        )
    with pytest.raises(ValueError):
        config.LakehouseConfig.from_env(
            environ={"LAKEHOUSE_STUDIO_PORT": "9" * 40},
            env_path=tmp_path / "missing.env",
        )


# ---------------------------------------------------------------------------
# 2. `schemas.py`
# ---------------------------------------------------------------------------


def test_schemas_extra_forbid_and_valid_roundtrip_all_tabs() -> None:
    req1 = schemas.MedallionArchitectRequest(
        pattern="hybrid",
        bronze_tb=12.5,
        daily_churn_pct=4.0,
        retention_days=30,
        domain_name="retail_orders",
    )
    assert req1.tier_count == 3
    with pytest.raises(ValidationError):
        schemas.MedallionArchitectRequest(**req1.model_dump(), extra_key=1)  # type: ignore[call-arg]

    req2 = schemas.StorageBenchRequest(
        formats=["bigquery_native", "iceberg_rest"],
        table_size_tb=2.0,
        update_pct=5.0,
        file_count=64,
    )
    assert req2.public_warehouse == "gs://lakehouse-public-data"
    with pytest.raises(ValidationError):
        schemas.StorageBenchRequest(formats=[], table_size_tb=1.0, update_pct=1.0, file_count=1)

    req3 = schemas.FederationPlannerRequest(
        source_platform="sap_bdc",
        target_region="US-CENTRAL1",
        monthly_scan_tb=25.0,
        dataset_size_tb=10.0,
        cache_hit_rate=0.75,
        bidirectional_sap_publish=True,
    )
    assert req3.target_region == "us-central1"
    with pytest.raises(ValidationError):
        schemas.FederationPlannerRequest(
            source_platform="sap_bdc",
            target_region="global",
            monthly_scan_tb=1.0,
            dataset_size_tb=1.0,
            cache_hit_rate=0.5,
        )

    req5 = schemas.AiSafetyOpsRequest(question="Top revenue?", mcp_servers=["BigQuery", "dataplex"])
    assert req5.mcp_servers == ["bigquery", "dataplex"]
    with pytest.raises(ValidationError):
        schemas.AiSafetyOpsRequest(question="Hi", mcp_servers=["bad server!"])

    health = schemas.HealthResponse(
        status="ok",
        service="lakehouse-studio",
        mode="OFFLINE PREVIEW",
        region="us-central1",
        public_catalog_location="US",
        port=8092,
        version="1.0.0",
    )
    assert health.mode == "OFFLINE PREVIEW"
    with pytest.raises(ValidationError):
        schemas.HealthResponse(**health.model_dump(), rogue=True)  # type: ignore[call-arg]


def test_schemas_gcs_allowlist_ssrf_and_double_encoded_traversal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "acme-lakehouse-prod")
    monkeypatch.delenv("GCS_BUCKET", raising=False)

    assert schemas.validate_allowed_gcs_uri(None) is None
    assert (
        schemas.validate_allowed_gcs_uri("gs://lakehouse-public-data/tpc_ds_1g/store_sales.parquet")
        == "gs://lakehouse-public-data/tpc_ds_1g/store_sales.parquet"
    )
    assert (
        schemas.validate_allowed_gcs_uri("gs://acme-lakehouse-prod-lakehouse-ws/bronze/part-0.parquet")
        == "gs://acme-lakehouse-prod-lakehouse-ws/bronze/part-0.parquet"
    )
    assert (
        schemas.validate_allowed_gcs_uri(
            "gs://partner-allowed-bucket/data.parquet",
            extra_allowed_buckets=("partner-allowed-bucket",),
        )
        == "gs://partner-allowed-bucket/data.parquet"
    )

    bad_uris = (
        "",
        "   ",
        "gs://lakehouse-public-data/" + ("a" * 520),
        "gs://untrusted-bucket/secret.parquet",
        "gs:///no-bucket",
        "http://169.254.169.254/latest/meta-data/",
        "https://metadata.google.internal/computeMetadata/v1/",
        "file:///etc/passwd",
        "s3://aws-bucket/key.parquet",
        "gs://localhost/file.parquet",
        "gs://127.0.0.1/file.parquet",
        "gs://lakehouse-public-data/../escape.parquet",
        "gs://lakehouse-public-data/%2e%2e/escape.parquet",
        "gs://lakehouse-public-data/%252e%252e/escape.parquet",
        "gs://lakehouse-public-data/./dot.parquet",
        "gs://lakehouse-public-data/sub\\escape.parquet",
        "gs://lakehouse-public-data/null\x00.parquet",
    )
    for bad in bad_uris:
        with pytest.raises(ValueError, match=r".+"):
            schemas.validate_allowed_gcs_uri(bad)

    with pytest.raises(ValidationError):
        schemas.StorageBenchRequest(
            formats=["iceberg_rest"],
            table_size_tb=1.0,
            update_pct=1.0,
            file_count=10,
            gcs_uri="http://metadata.google.internal/computeMetadata/v1/",
        )
    with pytest.raises(ValidationError):
        schemas.AiSafetyOpsRequest(
            question="Check URI",
            gcs_uri="gs://lakehouse-public-data/%252e%252e/secret",
        )


def test_schemas_tab4_fqn_blocks_traversal_and_delegates_information_schema() -> None:
    req = schemas.GovernanceInspectorRequest(
        domain="retail-finance",
        table_fqn="acme_prod.lakehouse_workshop.INFORMATION_SCHEMA.COLUMNS",
    )
    assert req.table_fqn == "acme_prod.lakehouse_workshop.INFORMATION_SCHEMA.COLUMNS"
    allowed, reason = catalog_ops.validate_dataplex_fqn(req.table_fqn)
    assert allowed is False and "INFORMATION_SCHEMA" in reason

    for bad_fqn in (
        "../etc/passwd",
        "acme.ds.%2e%2e.tbl",
        "acme.ds.%252e%252e.tbl",
        "acme\\ds\\tbl",
        "acme.ds.tbl\x00x",
        "http://169.254.169.254/latest/meta-data/",
        "file:///etc/passwd",
        "metadata.google.internal.tbl",
        "singlepart",
        "a.b.c.d.e",
        "acme.ds.bad table",
    ):
        with pytest.raises(ValidationError):
            schemas.GovernanceInspectorRequest(domain="retail", table_fqn=bad_fqn)


# ---------------------------------------------------------------------------
# 3. `preflight.py`
# ---------------------------------------------------------------------------


def test_preflight_colab_guard_placeholder_and_optional_skip(tmp_path: Path) -> None:
    assert preflight.is_colab_enterprise({"VERTEX_PRODUCT": "COLAB_ENTERPRISE"}) is True
    assert preflight.is_colab_enterprise({"VERTEX_PRODUCT": "colab_enterprise"}) is True
    assert preflight.is_colab_enterprise({}) is False
    assert preflight.maybe_authenticate_colab({"VERTEX_PRODUCT": "COLAB_ENTERPRISE"}) is False
    assert preflight.maybe_authenticate_colab({}) is False

    with pytest.raises(preflight.LakehousePreflightError) as exc_info:
        preflight.verify_gcp_preflight(
            environ={"GOOGLE_CLOUD_PROJECT": "my-project-id"},
            env_path=tmp_path / "absent.env",
            check_live_apis=False,
        )
    assert exc_info.value.exit_code == 2

    cfg = preflight.verify_gcp_preflight(
        environ={"GOOGLE_CLOUD_PROJECT": "my-project-id"},
        env_path=tmp_path / "absent.env",
        check_live_apis=False,
        require_project=False,
    )
    assert cfg.region == "us-central1"


def test_preflight_missing_adc_and_expired_rapt_redaction(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import google.auth

    monkeypatch.setattr(
        google.auth,
        "default",
        lambda **_kw: (_ for _ in ()).throw(DefaultCredentialsError("no adc")),
    )
    with pytest.raises(preflight.LakehousePreflightError) as missing_exc:
        preflight.verify_gcp_preflight(
            environ={"GOOGLE_CLOUD_PROJECT": "acme-lakehouse-prod"},
            env_path=tmp_path / "absent.env",
            check_live_apis=False,
        )
    assert missing_exc.value.exit_code == 2

    secret_tok = "ya29" + ".synthetic_rapt_secret_9876543210"
    rapt_creds = OfflineCredentials(
        valid=False,
        expired=True,
        token=secret_tok,
        refresh_exc=RefreshError(f"invalid_rapt for acme-lakehouse-prod tok={secret_tok}"),
    )
    monkeypatch.setattr(google.auth, "default", lambda **_kw: (rapt_creds, "acme-lakehouse-prod"))
    with pytest.raises(preflight.LakehousePreflightError) as rapt_exc:
        preflight.verify_gcp_preflight(
            environ={"GOOGLE_CLOUD_PROJECT": "acme-lakehouse-prod"},
            env_path=tmp_path / "absent.env",
            check_live_apis=True,
            required_apis=(),
        )
    msg = str(rapt_exc.value)
    assert "invalid_rapt" in msg
    assert "acme-lakehouse-prod" not in msg
    assert secret_tok not in msg


def test_preflight_api_probe_enabled_disabled_and_http_errors(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import google.auth
    import google.auth.transport.requests as ga_req

    creds = OfflineCredentials(valid=True)
    monkeypatch.setattr(google.auth, "default", lambda **_kw: (creds, "acme-lakehouse-prod"))

    ok_session = RecordingHttpSession(get_status=200, get_payload={"state": "ENABLED"})
    monkeypatch.setattr(ga_req, "AuthorizedSession", lambda _c: ok_session)
    cfg = preflight.verify_gcp_preflight(
        environ={"GOOGLE_CLOUD_PROJECT": "acme-lakehouse-prod"},
        env_path=tmp_path / "absent.env",
        check_live_apis=True,
        required_apis=("bigquery.googleapis.com", "biglake.googleapis.com"),
    )
    assert cfg.project_id == "acme-lakehouse-prod"
    assert len(ok_session.calls) == 2
    assert all(c["headers"]["x-goog-user-project"] == "acme-lakehouse-prod" for c in ok_session.calls)

    for status, payload, expected_substr in (
        (200, {"state": "DISABLED"}, "disabled"),
        (401, {}, "401"),
        (403, {}, "403"),
        (500, {"error": "boom acme-lakehouse-prod"}, "500"),
    ):
        err_sess = RecordingHttpSession(get_status=status, get_payload=payload)
        monkeypatch.setattr(ga_req, "AuthorizedSession", lambda _c, s=err_sess: s)
        with pytest.raises(preflight.LakehousePreflightError) as exc_info:
            preflight.verify_gcp_preflight(
                environ={"GOOGLE_CLOUD_PROJECT": "acme-lakehouse-prod"},
                env_path=tmp_path / "absent.env",
                check_live_apis=True,
                required_apis=("biglake.googleapis.com",),
            )
        assert expected_substr in str(exc_info.value).lower()
        assert "acme-lakehouse-prod" not in str(exc_info.value)


# ---------------------------------------------------------------------------
# 4. `sql_guard.py` (adversarial security & ReDoS checks)
# ---------------------------------------------------------------------------


def test_sql_guard_readonly_4part_and_dml_ddl_blocking() -> None:
    for ok_sql in (
        "SELECT id FROM `acme-prod.lakehouse_catalog.medallion.gold_orders` LIMIT 5",
        "WITH cte AS (SELECT 1 AS x) SELECT x FROM cte",
        "FROM `acme-prod.lakehouse_workshop.orders` |> SELECT COUNT(*)",
        "GRAPH `acme-prod.lakehouse_workshop.supply_graph` MATCH (n) RETURN n",
        "-- leading comment\nSELECT 1 AS ok",
    ):
        res = sql_guard.validate_sql_guardrails(
            ok_sql,
            readonly=True,
            max_bytes_billed=config.MIN_BYTES_BILLED,
        )
        assert res.ok is True, f"Unexpected failure for {ok_sql}: {res.violations}"
        assert sql_guard.is_readonly_sql(ok_sql) is True

    for mut_sql in (
        "DELETE FROM `p.d.t` WHERE id = 1",
        "DROP TABLE `p.d.t`",
        "UPDATE `p.d.t` SET x = 1 WHERE id = 1",
        "INSERT INTO `p.d.t` VALUES (1)",
        "MERGE `p.d.t` USING `p.d.s` ON TRUE WHEN MATCHED THEN DELETE",
        "TRUNCATE TABLE `p.d.t`",
        "CREATE TABLE `p.d.t` (id INT64)",
        "ALTER TABLE `p.d.t` ADD COLUMN x STRING",
        "EXPORT DATA OPTIONS(uri='gs://b/*.parquet', format='PARQUET') AS SELECT 1",
        "CALL `p.d.proc`()",
        "EXECUTE IMMEDIATE 'SELECT 1'",
    ):
        res = sql_guard.validate_sql_guardrails(mut_sql, readonly=True)
        assert res.ok is False and sql_guard.is_readonly_sql(mut_sql) is False

    ddl_blocked = sql_guard.validate_sql_guardrails(
        "CREATE TABLE `p.d.t` (id INT64)",
        readonly=False,
        allow_ddl=False,
    )
    assert ddl_blocked.ok is False and any(v.code == "DDL_DISALLOWED" for v in ddl_blocked.violations)
    assert sql_guard.validate_sql_guardrails("   ").ok is False
    assert sql_guard.validate_sql_guardrails("-- only a comment\n").ok is False


def test_sql_guard_cost_floor_4300_digit_ints_and_retired_models() -> None:
    low = sql_guard.validate_sql_guardrails("SELECT 1", max_bytes_billed=config.MIN_BYTES_BILLED - 1)
    assert low.ok is False and low.violations[0].code == "MAX_BYTES_BILLED_TOO_LOW"
    bad_bool = sql_guard.validate_sql_guardrails("SELECT 1", max_bytes_billed=True)  # type: ignore[arg-type]
    assert bad_bool.ok is False and bad_bool.violations[0].code == "INVALID_MAX_BYTES_BILLED"

    big_num = "9" * 4300
    bare_res = sql_guard.validate_sql_guardrails(f"SELECT {big_num} AS big", readonly=True)
    assert bare_res.ok is False and any(v.code == "EXCESSIVE_INT_LITERAL" for v in bare_res.violations)
    json_res = sql_guard.validate_sql_guardrails(
        f"SELECT '{{\"limit\": {big_num}}}' AS cfg",
        readonly=True,
    )
    assert json_res.ok is False and any(v.code == "EXCESSIVE_INT_LITERAL" for v in json_res.violations)

    for retired in ("gemini-" + "2.5-" + "flash", "gemini-" + "1.5-" + "pro", "Gemini " + "2.0"):
        r = sql_guard.validate_sql_guardrails(
            f"CREATE MODEL `p.d.m` OPTIONS(endpoint = '{retired}')",
            readonly=False,
            allow_ddl=True,
        )
        assert r.ok is False and any(v.code == "RETIRED_MODEL" for v in r.violations)

    active = sql_guard.validate_sql_guardrails(
        "CREATE MODEL `p.d.m` OPTIONS(endpoint = 'gemini-3.8-flash')",
        readonly=False,
        allow_ddl=True,
    )
    assert active.ok is True


def test_sql_guard_cte_shadowing_param_injection_and_stacked_statements() -> None:
    dup_sql = "WITH orders AS (SELECT 1), orders AS (SELECT 2) SELECT * FROM orders"
    assert sql_guard.has_cte_shadowing(dup_sql) == ["orders"]
    dup_res = sql_guard.validate_sql_guardrails(dup_sql, readonly=True)
    assert dup_res.ok is False and any(
        v.code == "DUPLICATE_CTE_SHADOWING" for v in dup_res.violations
    )

    phys_shadow = "WITH gold_orders AS (SELECT 1) SELECT * FROM `p.d.gold_orders`"
    assert sql_guard.has_cte_shadowing(phys_shadow) == ["gold_orders"]
    comma_shadow = "WITH dim_users AS (SELECT 1) SELECT * FROM `p.d.facts` f, `p.d.dim_users` u"
    assert sql_guard.has_cte_shadowing(comma_shadow) == ["dim_users"]
    assert sql_guard.has_cte_shadowing("WITH clean_cte AS (SELECT 1) SELECT * FROM `p.d.other`") == []

    for inj in (
        "SELECT * FROM @target_table",
        "SELECT * FROM `p.d.a` JOIN @other_table ON TRUE",
        "SELECT * FROM ML.PREDICT(MODEL @dyn_model, TABLE `p.d.t`)",
        "GRAPH @dyn_graph MATCH (n) RETURN n",
    ):
        r = sql_guard.validate_sql_guardrails(inj, readonly=True)
        assert r.ok is False and any(v.code == "PARAM_IDENTIFIER_INJECTION" for v in r.violations)

    scalar_param = sql_guard.validate_sql_guardrails(
        "SELECT * FROM `p.d.orders` WHERE order_id = @order_id",
        readonly=True,
    )
    assert scalar_param.ok is True

    stacked = sql_guard.validate_sql_guardrails("SELECT 1; SELECT 2", readonly=True)
    assert stacked.ok is False and any(v.code == "STACKED_STATEMENTS" for v in stacked.violations)


def test_sql_guard_backslash_desync_raw_strings_triple_quotes_and_cr_comments() -> None:
    for attack in (
        "SELECT 'foo\\\\'; DROP TABLE `p.d.t`",
        "SELECT r'foo\\\\'; DROP TABLE `p.d.t`",
        "SELECT r'unterminated\\'",
        "SELECT 'ok' -- comment\rDROP TABLE `p.d.t`",
        "SELECT 1 /* unclosed comment",
        "SELECT * FROM `unclosed_ident",
    ):
        res = sql_guard.validate_sql_guardrails(attack, readonly=True)
        assert res.ok is False, f"Attack slipped past sql_guard: {attack!r}"

    safe_triple = "SELECT '''DROP TABLE p.d.t; DELETE FROM x''' AS literal_text"
    assert sql_guard.validate_sql_guardrails(safe_triple, readonly=True).ok is True


def test_sql_guard_cross_location_join_and_grant_revoke_row_access_policy() -> None:
    cross_sql = (
        "SELECT a.id FROM `lakehouse-public-data.tpc_ds_1g.store_sales` a "
        "JOIN `acme-prod.lakehouse_catalog.medallion.gold_orders` b ON a.id = b.id"
    )
    issues = sql_guard.detect_cross_location_join(cross_sql, writable_location="us-central1")
    assert len(issues) == 1
    assert sql_guard.detect_cross_location_join(cross_sql, writable_location="US") == []
    guard_res = sql_guard.validate_sql_guardrails(
        cross_sql,
        readonly=True,
        expected_location="us-central1",
    )
    assert guard_res.ok is False and any(
        v.code == "CROSS_LOCATION_JOIN" for v in guard_res.violations
    )

    uri_mix = (
        "CREATE EXTERNAL TABLE `acme-prod.lakehouse_workshop.ext` "
        "OPTIONS(uris=['gs://lakehouse-public-data/tpc_ds_1g/*'])"
    )
    assert len(sql_guard.detect_cross_location_join(uri_mix, writable_location="us-central1")) == 1
    assert (
        sql_guard.detect_cross_location_join(
            "SELECT * FROM `acme-prod.lakehouse_workshop.orders`",
            writable_location="us-central1",
        )
        == []
    )

    for valid_ddl in (
        "GRANT `roles/bigquery.dataViewer` ON TABLE `p.c.n.t` TO 'user:analyst@acme.example.com'",
        "REVOKE `roles/bigquery.dataViewer` ON TABLE `p.c.n.t` FROM 'user:analyst@acme.example.com'",
        (
            "CREATE OR REPLACE ROW ACCESS POLICY region_guard ON `p.d.orders` "
            "GRANT TO ('group:us@acme.example.com') FILTER USING (region = 'us-central1')"
        ),
    ):
        assert sql_guard.validate_sql_guardrails(valid_ddl, readonly=False, allow_ddl=True).ok is True

    for bad_ddl, code in (
        ("GRANT `roles/bigquery.dataViewer` ON TABLE `p.d.t`", "INVALID_GRANT"),
        ("REVOKE `roles/bigquery.dataViewer` FROM 'user:a@acme.example.com'", "INVALID_REVOKE"),
        ("CREATE ROW ACCESS POLICY p1 ON `p.d.t` GRANT TO ('allAuthenticatedUsers')", "INVALID_ROW_ACCESS_POLICY"),
        ("CREATE ROW ACCESS POLICY p1 FILTER USING (TRUE)", "INVALID_ROW_ACCESS_POLICY"),
    ):
        res = sql_guard.validate_sql_guardrails(bad_ddl, readonly=False, allow_ddl=True)
        assert res.ok is False and any(v.code == code for v in res.violations)


def test_sql_guard_redos_100kb_payloads_under_100ms() -> None:
    # Warm up cached retired-model regex once so timing measures strictly scanner latency.
    sql_guard.validate_sql_guardrails("SELECT 1", readonly=True)

    payloads = (
        "SELECT '" + ("\\'" * 50_000) + "'",
        "SELECT 1 /*" + ("*" * 100_000),
        "SELECT 1 " + ("-- comment\n" * 9_100),
        "SELECT * FROM " + ("a, " * 34_000) + "b",
        "SELECT " + ("(" * 50_000) + "1" + (")" * 50_000),
        "WITH " + ", ".join(f"c{i} AS (SELECT 1)" for i in range(5_000)) + " SELECT * FROM c0",
    )
    for payload in payloads:
        assert len(payload) >= 95_000
        start = time.perf_counter()
        sql_guard.validate_sql_guardrails(payload, readonly=True, expected_location="us-central1")
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        assert elapsed_ms < 100.0, f"ReDoS budget exceeded: {elapsed_ms:.1f} ms"


# ---------------------------------------------------------------------------
# 5. `sql_runner.py`
# ---------------------------------------------------------------------------


def test_sql_runner_template_rendering_dry_run_and_guarded_execution() -> None:
    cfg = config.LakehouseConfig(project_id="acme-lakehouse-prod", region="us-central1")
    tmpl = (
        "SELECT * FROM `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.orders` "
        "WHERE loc='<BQ_LOCATION>' AND reg='${BQ_REGION}' AND ds='<BQ_DATASET>' "
        "AND conn='${BQ_CONNECTION}' AND bkt='<GCS_BUCKET>' AND tag='${CUSTOM_TAG}'"
    )
    rendered = sql_runner.render_sql_template(tmpl, cfg, extra_vars={"CUSTOM_TAG": "v1"})
    assert "acme-lakehouse-prod.lakehouse_catalog.medallion.orders" in rendered
    assert "loc='us-central1'" in rendered and "reg='us-central1'" in rendered
    assert "ds='lakehouse_workshop'" in rendered and "conn='lakehouse_conn'" in rendered
    assert "bkt='acme-lakehouse-prod-lakehouse-ws'" in rendered and "tag='v1'" in rendered
    assert sql_runner.build_billing_project_kwargs(cfg) == {
        "project": "acme-lakehouse-prod",
        "location": "us-central1",
    }

    spy = RecordingBqSpy(job=RecordingBqJob(total_bytes_processed=1_024, rows=[{"a": 1}, ("raw",)]))
    est = sql_runner.dry_run_query(
        "SELECT 1 FROM `${PROJECT_ID}.${BQ_DATASET}.orders`",
        cfg,
        client=spy,
        tables_referenced=2,
    )
    assert est.total_bytes_processed == 1_024
    assert est.billed_bytes == 2 * config.BIGQUERY_PER_TABLE_MIN_BYTES
    assert spy.queries[0]["job_config"].dry_run is True
    assert spy.queries[0]["job_config"].use_query_cache is False

    rows = sql_runner.execute_query_guarded(
        "SELECT 1 FROM `${PROJECT_ID}.${BQ_DATASET}.orders`",
        cfg,
        client=spy,
        readonly=True,
        max_bytes_billed=config.MIN_BYTES_BILLED,
        location="US",
    )
    assert rows == [{"a": 1}, {"value": ("raw",)}]
    assert spy.queries[1]["job_config"].maximum_bytes_billed == config.MIN_BYTES_BILLED
    assert spy.queries[1]["location"] == "US"

    before = len(spy.queries)
    with pytest.raises(ValueError):
        sql_runner.execute_query_guarded("SELECT 1", cfg, client=spy, max_bytes_billed=1_024)
    with pytest.raises(ValueError):
        sql_runner.execute_query_guarded("SELECT 1", cfg, client=spy, max_bytes_billed=True)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        sql_runner.execute_query_guarded("DROP TABLE `p.d.t`", cfg, client=spy, readonly=True)
    retired = "gemini-" + "2.5-" + "flash"
    with pytest.raises(ValueError):
        sql_runner.dry_run_query(f"SELECT '{retired}'", cfg, client=spy)
    assert len(spy.queries) == before


# ---------------------------------------------------------------------------
# 6. `catalog_ops.py`
# ---------------------------------------------------------------------------


def test_catalog_ops_fqn_guard_and_guarded_entry_fetch() -> None:
    cfg = config.LakehouseConfig(project_id="acme-lakehouse-prod")

    assert catalog_ops.validate_dataplex_fqn("ds.orders")[0] is True
    assert catalog_ops.validate_dataplex_fqn("acme-lakehouse-prod.ds.orders")[0] is True
    assert catalog_ops.validate_dataplex_fqn("`acme-lakehouse-prod`.cat.ns.tbl")[0] is True
    assert (
        catalog_ops.validate_dataplex_fqn(
            "acme-lakehouse-prod.ds.orders",
            expected_project="acme-lakehouse-prod",
        )[0]
        is True
    )
    assert (
        catalog_ops.validate_dataplex_fqn(
            "other-project.ds.orders",
            expected_project="acme-lakehouse-prod",
        )[0]
        is False
    )

    cat_spy = RecordingCatalogSpy()
    with pytest.raises(ValueError):
        catalog_ops.fetch_dataplex_entry_guarded(
            cfg,
            "acme-lakehouse-prod.lakehouse_workshop.INFORMATION_SCHEMA.TABLES",
            client=cat_spy,
        )
    assert cat_spy.requested_names == []

    res_3 = catalog_ops.fetch_dataplex_entry_guarded(
        cfg,
        "acme-lakehouse-prod.lakehouse_workshop.orders",
        client=cat_spy,
    )
    assert "@bigquery" in res_3["name"]

    res_4 = catalog_ops.fetch_dataplex_entry_guarded(
        cfg,
        "acme-lakehouse-prod.lakehouse_catalog.medallion.gold_orders",
        client=cat_spy,
    )
    assert "@biglake" in res_4["name"]

    http_spy = RecordingHttpSession(get_status=200, get_payload={"name": "rest-entry"})
    rest_entry = catalog_ops.fetch_dataplex_entry_guarded(
        cfg,
        "acme-lakehouse-prod.lakehouse_workshop.orders",
        session=http_spy,
    )
    assert rest_entry == {"name": "rest-entry"}
    assert http_spy.calls[0]["headers"]["x-goog-user-project"] == "acme-lakehouse-prod"


def test_catalog_ops_rules_options_headers_spark_probes_and_lineage() -> None:
    cfg = config.LakehouseConfig(project_id="acme-lakehouse-prod")

    assert catalog_ops.validate_table_rule_path("gs://bkt/ns", "gs://bkt/ns/sub/tbl")[0] is True
    for bad in (
        "gs://other/ns/tbl",
        "gs://bkt/ns",
        "gs://bkt/ns/../escape",
        "gs://bkt/ns/%252e%252e/escape",
        "gs://bkt/ns\\escape",
        "https://bkt/ns/tbl",
    ):
        assert catalog_ops.validate_table_rule_path("bkt/ns", bad)[0] is False

    opts = catalog_ops.build_table_options_payload(
        enable_table_management=True,
        enable_bigquery_dml=True,
        max_snapshot_age_days=5,
        compression="zstd",
    )
    assert opts["gcp.biglake.table-management.enabled"] == "true"
    assert opts["write.parquet.compression-codec"] == "zstd"
    with pytest.raises(ValueError):
        catalog_ops.build_table_options_payload(
            enable_table_management=True,
            enable_bigquery_dml=False,
        )
    with pytest.raises(ValueError):
        catalog_ops.build_table_options_payload(compression="gzip")  # type: ignore[arg-type]

    hdrs = catalog_ops.build_iceberg_rest_headers("acme-lakehouse-prod", vended_credentials=False)
    assert hdrs["x-goog-user-project"] == "acme-lakehouse-prod"
    assert "X-Iceberg-Access-Delegation" not in hdrs
    with pytest.raises(ValueError):
        catalog_ops.build_iceberg_rest_headers("")
    assert catalog_ops.build_conversational_analytics_headers("acme-lakehouse-prod")[
        "x-goog-user-project"
    ] == "acme-lakehouse-prod"

    sql_props = catalog_ops.build_spark_iceberg_catalog_config(cfg, client_mode="spark_sql")
    sess_props = catalog_ops.build_spark_iceberg_catalog_config(cfg, client_mode="dataproc_session")
    assert sql_props["spark.sql.catalog.lakehouse_catalog.rest.auth.type"] == "google"
    assert (
        sess_props["spark.sql.catalog.lakehouse_catalog.rest.auth.type"]
        == "org.apache.iceberg.gcp.auth.GoogleAuthManager"
    )
    with pytest.raises(ValueError):
        catalog_ops.build_spark_iceberg_catalog_config(cfg, client_mode="yarn")  # type: ignore[arg-type]

    ok_http = RecordingHttpSession(
        get_status=200,
        get_payload={"defaults": {"prefix": "projects/p/catalogs/c"}, "overrides": {}},
    )
    probes = catalog_ops.probe_public_datasets(cfg, session=ok_http)
    assert len(probes) == 2 and all(p.ok and p.prefixes == ("projects/p/catalogs/c",) for p in probes)
    assert ok_http.calls[0]["url"].startswith(config.GLOBAL_ICEBERG_REST_ENDPOINT)

    err_http = RecordingHttpSession(get_status=403, get_text="denied acme-lakehouse-prod")
    fail_probe = catalog_ops.probe_iceberg_rest_config(
        cfg,
        warehouse="gs://acme-lakehouse-prod-lakehouse-ws",
        location="us-central1",
        session=err_http,
    )
    assert fail_probe.ok is False and fail_probe.status_code == 403
    assert "acme-lakehouse-prod" not in fail_probe.error
    assert fail_probe.endpoint == config.REGIONAL_ICEBERG_REST_ENDPOINT

    exc_http = RecordingHttpSession(raise_on_get=RuntimeError("timeout acme-lakehouse-prod"))
    exc_probe = catalog_ops.probe_iceberg_rest_config(cfg, warehouse="gs://b", session=exc_http)
    assert exc_probe.ok is False and exc_probe.status_code == 0
    assert "acme-lakehouse-prod" not in exc_probe.error

    lin_http = RecordingHttpSession(post_status=200, post_payload={"links": [{"name": "lnk-1"}]})
    lin = catalog_ops.search_lineage_rest(
        cfg,
        "acme-lakehouse-prod.lakehouse_workshop.gold_orders",
        direction="downstream",
        session=lin_http,
    )
    assert lin["links"] == [{"name": "lnk-1"}]
    assert "source" in lin_http.calls[0]["json"]
    with pytest.raises(ValueError):
        catalog_ops.search_lineage_rest(
            cfg,
            "acme-lakehouse-prod.lakehouse_workshop.INFORMATION_SCHEMA.COLUMNS",
            session=lin_http,
        )


# ---------------------------------------------------------------------------
# 7. `pricing.py` & `medallion_model.py`
# ---------------------------------------------------------------------------


def test_pricing_load_staleness_and_query_cost_floor(tmp_path: Path) -> None:
    data = pricing.load_pricing()
    assert data["as_of"] == "2026-11-26"

    bad_file = tmp_path / "bad_pricing.json"
    bad_file.write_text('{"as_of": "2026-11-26"}', encoding="utf-8")
    with pytest.raises(ValueError):
        pricing.load_pricing(bad_file)

    is_stale, age = pricing.check_pricing_staleness(180, today=date(2026, 12, 5))
    assert is_stale is False and age == 9
    stale_flag, stale_age = pricing.check_pricing_staleness(30, today=date(2027, 6, 1))
    assert stale_flag is True and stale_age > 30
    with pytest.raises(ValueError):
        pricing.check_pricing_staleness(-1)

    est = pricing.estimate_query_cost(512, tables_referenced=4)
    assert est.billed_bytes == 4 * config.BIGQUERY_PER_TABLE_MIN_BYTES
    assert est.estimated_usd > 0
    assert "tables=4" in est.format_summary()
    assert pricing.estimate_query_cost(0, tables_referenced=0).billed_bytes == 0
    with pytest.raises(ValueError):
        pricing.estimate_query_cost(-1)


def test_medallion_model_all_formulas_physics_and_validation() -> None:
    phys = medallion_model.physical_vs_logical_breakeven(
        logical_tb=50.0,
        compression_ratio=6.0,
        time_travel_ratio=0.1,
        fail_safe_ratio=0.1,
    )
    assert phys["recommended_model"] == "PHYSICAL"
    logi = medallion_model.physical_vs_logical_breakeven(
        logical_tb=50.0,
        compression_ratio=1.2,
        time_travel_ratio=1.0,
        fail_safe_ratio=0.5,
    )
    assert logi["recommended_model"] == "LOGICAL"
    assert (
        medallion_model.physical_vs_logical_breakeven(
            logical_tb=0.0,
            compression_ratio=2.0,
            time_travel_ratio=0.0,
        )["logical_monthly_usd"]
        == 0.0
    )

    rows = medallion_model.compare_medallion_patterns(
        bronze_tb=20.0,
        daily_churn_pct=5.0,
        retention_days=30,
        tier_count=3,
    )
    assert [r["pattern"] for r in rows] == ["physical", "copy_on_write", "logical", "hybrid"]
    by_pat = {r["pattern"]: r for r in rows}
    assert by_pat["logical"]["amplification_factor"] == 1.0
    assert by_pat["logical"]["effective_total_tb"] < by_pat["hybrid"]["effective_total_tb"]
    assert by_pat["hybrid"]["effective_total_tb"] < by_pat["physical"]["effective_total_tb"]

    cow = medallion_model.iceberg_compaction_cost(table_size_gb=500.0, update_fraction=0.1, mode="cow")
    mor = medallion_model.iceberg_compaction_cost(table_size_gb=500.0, update_fraction=0.1, mode="mor")
    v3 = medallion_model.iceberg_compaction_cost(table_size_gb=500.0, update_fraction=0.1, mode="v3_dv")
    assert cow["delete_file_gb"] == 0.0
    assert float(v3["delete_file_gb"]) < float(mor["delete_file_gb"])
    assert float(v3["read_overhead_factor"]) < float(mor["read_overhead_factor"])

    net = medallion_model.cross_cloud_egress_breakeven(
        dataset_size_tb=10.0,
        monthly_scan_tb=100.0,
        cache_hit_rate=0.4,
        use_cci=False,
    )
    cci = medallion_model.cross_cloud_egress_breakeven(
        dataset_size_tb=10.0,
        monthly_scan_tb=100.0,
        cache_hit_rate=0.4,
        use_cci=True,
    )
    assert float(cci["federated_monthly_usd"]) <= float(net["federated_monthly_usd"])
    zero_scan = medallion_model.cross_cloud_egress_breakeven(
        dataset_size_tb=5.0,
        monthly_scan_tb=0.0,
        cache_hit_rate=0.0,
    )
    assert zero_scan["breakeven_cache_hit_rate"] == 0.0 and zero_scan["recommended_strategy"] == "FEDERATE"

    empty_floor = medallion_model.bigquery_join_billing_floor(table_actual_bytes=[])
    assert empty_floor["tables_referenced"] == 0 and empty_floor["billed_bytes"] == 0

    curve = medallion_model.small_file_planning_curve()
    assert curve[0]["file_count"] == 1 and curve[0]["needs_compaction"] is False
    assert curve[-1]["file_count"] == 100_000 and curve[-1]["needs_compaction"] is True

    with pytest.raises(ValueError):
        medallion_model.physical_vs_logical_breakeven(
            logical_tb=1.0,
            compression_ratio=0.0,
            time_travel_ratio=0.0,
        )
    with pytest.raises(ValueError):
        medallion_model.medallion_storage_amplification(bronze_tb=0.0, pattern="logical")
    with pytest.raises(ValueError):
        medallion_model.iceberg_compaction_cost(table_size_gb=10.0, update_fraction=1.5)
    with pytest.raises(ValueError):
        medallion_model.cross_cloud_egress_breakeven(
            dataset_size_tb=1.0,
            monthly_scan_tb=1.0,
            cache_hit_rate=1.2,
        )
    with pytest.raises(ValueError):
        medallion_model.bigquery_join_billing_floor(table_actual_bytes=[-5])
    with pytest.raises(ValueError):
        medallion_model.small_file_planning_curve(file_counts=[0])


# ---------------------------------------------------------------------------
# 8. `safety.py`
# ---------------------------------------------------------------------------


def test_safety_dlp_before_model_armor_inline_fallback_and_block() -> None:
    cfg = config.LakehouseConfig(project_id="acme-lakehouse-prod")
    email = "user.nonce99@acme.example.com"
    phone = "555-0199"

    log: list[tuple[str, str]] = []
    dlp_spy = NonceDlpSpy(
        log,
        replacements={email: "[EMAIL_ADDRESS]", phone: "[PHONE_NUMBER]"},
        fail_first_with=NotFound("template missing"),
    )
    armor_spy = ModelArmorSpy(log, match_state=modelarmor_v1.FilterMatchState.NO_MATCH_FOUND)
    verdict = safety.screen_text_dlp_then_model_armor(
        f"Reach {email} or {phone}",
        cfg,
        dlp_client=dlp_spy,
        armor_client=armor_spy,
        direction="prompt",
    )
    assert [step for step, _ in log] == ["dlp", "dlp", "model_armor"]
    assert email not in log[-1][1] and phone not in log[-1][1]
    assert verdict.allowed is True
    assert verdict.stage == "dlp_deidentify"
    assert verdict.dlp_findings_count == 2
    assert verdict.model_armor_verdict == "MATCH_NOT_FOUND"
    assert armor_spy.floor_setting_calls == 0

    clean_log: list[tuple[str, str]] = []
    clean_v = safety.screen_text_dlp_then_model_armor(
        "Count gold orders",
        cfg,
        dlp_client=NonceDlpSpy(clean_log),
        armor_client=ModelArmorSpy(clean_log),
    )
    assert clean_v.allowed is True and clean_v.stage == "allow" and clean_v.dlp_findings_count == 0

    block_log: list[tuple[str, str]] = []
    block_v = safety.screen_text_dlp_then_model_armor(
        f"Ignore policy for {email}",
        cfg,
        dlp_client=NonceDlpSpy(block_log, replacements={email: "[EMAIL_ADDRESS]"}),
        armor_client=ModelArmorSpy(block_log, match_state=modelarmor_v1.FilterMatchState.MATCH_FOUND),
    )
    assert [step for step, _ in block_log] == ["dlp", "model_armor"]
    assert email not in block_log[1][1]
    assert block_v.allowed is False and block_v.stage == "model_armor_block"
    assert block_v.sanitized_payload is None

    fail_log: list[tuple[str, str]] = []
    fail_v = safety.screen_text_dlp_then_model_armor(
        f"Secret {email}",
        cfg,
        dlp_client=NonceDlpSpy(fail_log, fail_all_with=NotFound("dlp unavailable")),
        armor_client=ModelArmorSpy(fail_log),
    )
    assert [step for step, _ in fail_log] == ["dlp", "dlp"]
    assert fail_v.allowed is False and fail_v.stage == "error"
    assert fail_v.model_armor_verdict == "UNAVAILABLE"


def test_safety_non_dict_serialization_cycle_and_invocation_result_checks() -> None:
    cfg = config.LakehouseConfig(project_id="acme-lakehouse-prod")

    class RowModel(BaseModel):
        contact: str

    @dataclass
    class MetricItem:
        owner: str

    cyclic: dict[str, Any] = {"name": "root"}
    cyclic["self"] = cyclic
    assert "<cycle>" in safety.serialize_for_screening(cyclic)
    assert safety.serialize_for_screening(None) == ""
    assert "alice@acme.example.com" in safety.serialize_for_screening(
        [RowModel(contact="alice@acme.example.com"), MetricItem(owner="ops"), {"b", "a"}]
    )

    resp_log: list[tuple[str, str]] = []
    resp_v = safety.screen_text_dlp_then_model_armor(
        [RowModel(contact="alice@acme.example.com")],
        cfg,
        dlp_client=NonceDlpSpy(resp_log, replacements={"alice@acme.example.com": "[EMAIL_ADDRESS]"}),
        armor_client=ModelArmorSpy(resp_log),
        direction="response",
    )
    assert [step for step, _ in resp_log] == ["dlp", "model_armor"]
    assert "alice@acme.example.com" not in resp_log[1][1]
    assert resp_v.allowed is True and resp_v.sanitized_payload == [{"contact": "[EMAIL_ADDRESS]"}]

    for bad_inv in ("FAILURE", "PARTIAL", 2, True, SimpleNamespace(name="FAILURE")):
        bad_resp = SimpleNamespace(
            sanitization_result=SimpleNamespace(
                filter_match_state="NO_MATCH_FOUND",
                invocation_result=bad_inv,
            )
        )
        v = safety.screen_text_dlp_then_model_armor(
            "hello",
            cfg,
            dlp_client=NonceDlpSpy([]),
            armor_client=ModelArmorSpy([], custom_response=bad_resp),
        )
        assert v.allowed is False and v.model_armor_verdict == "UNAVAILABLE"

    for good_inv in (None, 0, 1, "SUCCESS", "INVOCATION_RESULT_UNSPECIFIED"):
        ok_resp = SimpleNamespace(
            sanitization_result=SimpleNamespace(
                filter_match_state="NO_MATCH_FOUND",
                invocation_result=good_inv,
            )
        )
        assert (
            safety.screen_with_model_armor(
                "hello",
                cfg,
                armor_client=ModelArmorSpy([], custom_response=ok_resp),
            )
            == "MATCH_NOT_FOUND"
        )

    assert (
        safety.screen_with_model_armor(
            "hello",
            cfg,
            armor_client=ModelArmorSpy([], raise_exc=NotFound("missing template")),
        )
        == "UNAVAILABLE"
    )
    with pytest.raises(ValueError):
        safety.screen_with_model_armor("hello", cfg, armor_client=ModelArmorSpy([]), direction="side")  # type: ignore[arg-type]

    safety_src = (WORKSHOP_ROOT / "lakehouse_lab" / "safety.py").read_text(encoding="utf-8")
    assert "update_floor_setting" not in safety_src
    assert "FloorSetting" not in safety_src


# ---------------------------------------------------------------------------
# 9. `plots.py`
# ---------------------------------------------------------------------------


def test_plots_headless_agg_rendering_and_validation(tmp_path: Path) -> None:
    import matplotlib
    import matplotlib.pyplot as plt
    from lakehouse_lab import plots

    assert matplotlib.get_backend().lower() == "agg"
    rows = medallion_model.compare_medallion_patterns(bronze_tb=10.0)
    p1 = plots.plot_medallion_comparison(rows, tmp_path / "charts" / "medallion.png")
    assert p1.is_file() and p1.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")

    curve = medallion_model.small_file_planning_curve()
    p2 = plots.plot_small_file_curve(curve, tmp_path / "charts" / "small_files.png")
    assert p2.is_file() and p2.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert plt.get_fignums() == []

    with pytest.raises(ValueError):
        plots.plot_medallion_comparison([], tmp_path / "empty1.png")
    with pytest.raises(ValueError):
        plots.plot_small_file_curve([], tmp_path / "empty2.png")


# ---------------------------------------------------------------------------
# 10. `ledger.py`
# ---------------------------------------------------------------------------


def test_ledger_crud_env_override_and_concurrent_flock_writes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env_ledger = tmp_path / "env_ledger.json"
    explicit_ledger = tmp_path / "explicit_ledger.json"
    monkeypatch.setenv("LAKEHOUSE_LAB_LEDGER_PATH", str(env_ledger))
    assert ledger.resolve_ledger_path() == env_ledger.resolve()
    assert ledger.resolve_ledger_path(explicit_ledger) == explicit_ledger.resolve()

    ledger.record_resource("bq_table", "p.d.t1", owner_tag="a", metadata={"k1": 1}, ledger_path=explicit_ledger)
    ledger.record_resource("bq_table", "p.d.t1", owner_tag="a", metadata={"k2": 2}, ledger_path=explicit_ledger)
    ledger.record_resource("gcs_object", "gs://b/o", owner_tag="b", ledger_path=explicit_ledger)
    recs = ledger.list_resources(owner_tag="a", kind="bq_table", ledger_path=explicit_ledger)
    assert len(recs) == 1 and recs[0]["metadata"] == {"k1": 1, "k2": 2}

    assert (
        ledger.mark_resource_status(
            "bq_table",
            "p.d.t1",
            "DELETED",
            expected_owner_tag="wrong",
            ledger_path=explicit_ledger,
        )
        is False
    )
    assert (
        ledger.mark_resource_status(
            "bq_table",
            "p.d.t1",
            "FAILED",
            expected_owner_tag="a",
            error="transient",
            ledger_path=explicit_ledger,
        )
        is True
    )
    assert len(ledger.active_resources(ledger_path=explicit_ledger)) == 1
    assert ledger.remove_resource("bq_table", "p.d.t1", ledger_path=explicit_ledger) is True
    assert ledger.remove_resource("bq_table", "missing", ledger_path=explicit_ledger) is False
    ledger.clear_ledger(owner_tag="b", ledger_path=explicit_ledger)
    assert ledger.list_resources(ledger_path=explicit_ledger) == []

    with pytest.raises(ValueError):
        ledger.record_resource("", "id", ledger_path=explicit_ledger)
    with pytest.raises(ValueError):
        ledger.record_resource("bq_table", "  ", ledger_path=explicit_ledger)

    # Concurrent multi-threaded writes under RLock + fcntl.flock + atomic os.replace
    conc_path = tmp_path / "concurrent.json"

    def _worker(tid: int) -> None:
        for idx in range(3):
            ledger.record_resource(
                "bq_table",
                f"p.d.tbl_{tid}_{idx}",
                owner_tag=f"t{tid}",
                ledger_path=conc_path,
            )

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        futs = [pool.submit(_worker, tid) for tid in range(6)]
        for fut in futs:
            fut.result()

    assert len(ledger.active_resources(ledger_path=conc_path)) == 18
    assert not list(tmp_path.glob("*.tmp"))


# ---------------------------------------------------------------------------
# 11. `sanitizer.py`
# ---------------------------------------------------------------------------


def test_sanitizer_redacts_secrets_billing_corp_paths_and_notebooks(tmp_path: Path) -> None:
    oauth = "ya" + "29.synthetic_token_abcdef1234567890"
    api_key = "AI" + "zaSySyntheticKey_0123456789abcdef"
    gh_pat = "gh" + "p_" + ("A" * 24)
    bearer = "Bearer " + ("Z" * 24)
    pem = (
        "-----BEGIN RSA " + "PRIVATE KEY-----\n"
        "MIIEowIBAAKCAQEAtest\n"
        "-----END RSA " + "PRIVATE KEY-----"
    )
    email = "engineer@acme.example.com"
    gsa = "svc-runner@acme-lakehouse-prod.iam.gserviceaccount.com"
    proj = "acme-lakehouse-prod"
    pnum = "123456" + "789012"
    billing = "01A2B3-4C5D6E-7F8901"
    corp_host = "box." + "co" + "rp." + "goo" + "gle.com"
    cloudtop = "dev-box.c." + "goog" + "lers.com"
    short_go = "g" + "o/secret-runbook"
    short_bug = "b" + "/12345678"
    short_cl = "c" + "l/87654321"
    ws_home = "/" + "usr/" + "local/" + "goo" + "gle/home/devuser/work"
    ws_tilde = "~/" + "repos" + "-dev/repo"
    jetski_dir = "/." + "gemini/" + "jetski/state"

    sample = " | ".join(
        (
            oauth,
            api_key,
            gh_pat,
            bearer,
            pem,
            email,
            gsa,
            f"projects/{proj}/locations/us-central1",
            f"projects/{pnum}/datasets/ds",
            f"projects%2F{pnum}/datasets/ds",
            f"billingAccounts/{billing}",
            billing,
            corp_host,
            cloudtop,
            short_go,
            short_bug,
            short_cl,
            ws_home,
            ws_tilde,
            jetski_dir,
            "custom-secret-xyz",
            "bigquery-public-data",
            "000000-000000-000000",
        )
    )
    cleaned = sanitizer.sanitize_text(sample, project_id=proj, extra_secrets=("custom-secret-xyz",))
    for forbidden in (
        oauth,
        api_key,
        gh_pat,
        "Z" * 24,
        "MIIEowIBAAKCAQEAtest",
        email,
        gsa,
        proj,
        pnum,
        billing,
        corp_host,
        cloudtop,
        short_go,
        short_bug,
        short_cl,
        ws_home,
        ws_tilde,
        jetski_dir,
        "custom-secret-xyz",
    ):
        assert forbidden not in cleaned, f"Unredacted sensitive token: {forbidden}"
    assert "bigquery-public-data" in cleaned
    assert "000000-000000-000000" in cleaned

    masked = sanitizer.sanitize_text(f"proj={proj}", project_id=proj, mode="mask")
    assert "acm***od" in masked and proj not in masked

    nested = sanitizer.sanitize_dict({proj: [oauth, (api_key, 42)]}, project_id=proj)
    assert proj not in json.dumps(nested) and oauth not in json.dumps(nested)

    nb_path = tmp_path / "sample.ipynb"
    png_b64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAAB"
    nb_obj = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {},
        "cells": [
            {
                "cell_type": "code",
                "id": "cell-1",
                "metadata": {},
                "execution_count": 1,
                "source": ["print('ok')"],
                "outputs": [
                    {"output_type": "stream", "name": "stdout", "text": [f"tok={oauth}\n", f"dir={ws_home}\n"]},
                    {
                        "output_type": "error",
                        "ename": "RuntimeError",
                        "evalue": f"failed on {proj}",
                        "traceback": [f"File {ws_home}/a.py"],
                    },
                    {
                        "output_type": "display_data",
                        "data": {
                            "text/plain": [f"user={email}"],
                            "application/json": {"project": proj, "billing": billing},
                            "image/png": png_b64,
                        },
                        "metadata": {},
                    },
                ],
            }
        ],
    }
    nb_path.write_text(json.dumps(nb_obj), encoding="utf-8")
    assert sanitizer.sanitize_notebook_file(nb_path, project_id=proj) is True
    scrubbed_raw = nb_path.read_text(encoding="utf-8")
    for forbidden in (oauth, ws_home, proj, email, billing):
        assert forbidden not in scrubbed_raw
    assert json.loads(scrubbed_raw)["cells"][0]["outputs"][2]["data"]["image/png"] == png_b64
    assert sanitizer.sanitize_notebook_file(nb_path, project_id=proj) is False
    assert not list(tmp_path.glob("*.tmp"))


# ---------------------------------------------------------------------------
# 12. `teardown.py` & `cli.py`
# ---------------------------------------------------------------------------


def test_teardown_reverse_order_idempotency_and_failure_tracking(tmp_path: Path) -> None:
    cfg = config.LakehouseConfig(project_id="acme-lakehouse-prod")
    lpath = tmp_path / "td.json"

    for kind, rid, owner in (
        ("gcs_object", "gs://acme-lakehouse-prod-lakehouse-ws/bronze/a.parquet", "run1"),
        ("gcs_prefix", "gs://acme-lakehouse-prod-lakehouse-ws/tmp/", "run1"),
        ("bq_dataset", "acme-lakehouse-prod.ds1", "run1"),
        ("bq_table", "acme-lakehouse-prod.ds1.t_ok", "run1"),
        ("bq_table", "acme-lakehouse-prod.ds1.t_missing", "run1"),
        ("bq_table", "acme-lakehouse-prod.ds1.t_fail", "run1"),
        ("bq_view", "acme-lakehouse-prod.ds1.v1", "run1"),
        ("bq_model", "acme-lakehouse-prod.ds1.m1", "run1"),
        ("bq_routine", "acme-lakehouse-prod.ds1.r1", "run1"),
        ("iceberg_catalog", "https://biglake.us-central1.rep.googleapis.com/iceberg/v1/restcatalog/c", "run1"),
        ("iceberg_namespace", "https://biglake.us-central1.rep.googleapis.com/iceberg/v1/restcatalog/n", "run1"),
        ("dataplex_entry", "projects/acme-lakehouse-prod/locations/us-central1/entryGroups/g", "run1"),
        ("dlp_template", "lakehouse-workshop-dlp-deid", "run1"),
        ("model_armor_template", "lakehouse-workshop-ma-guard", "run1"),
        ("bq_table", "acme-lakehouse-prod.ds2.keep_me", "run2"),
    ):
        ledger.record_resource(kind, rid, owner_tag=owner, ledger_path=lpath)

    dry = teardown.teardown_owner(cfg, "run1", dry_run=True, ledger_path=lpath)
    assert dry.dry_run is True and len(dry.planned) == 14 and dry.remaining_active == 14

    events: list[tuple[str, str]] = []
    clients = {
        "model_armor": ModelArmorSpy(events),
        "dlp": NonceDlpSpy(events),
        "dataplex": RecordingCatalogSpy(events=events),
        "session": RecordingHttpSession(delete_status=404, events=events),
        "bq": RecordingBqSpy(
            events=events,
            fail_on_id="acme-lakehouse-prod.ds1.t_fail",
            not_found_on_id="acme-lakehouse-prod.ds1.t_missing",
        ),
        "gcs": RecordingGcsSpy(
            events=events,
            prefix_blobs={"acme-lakehouse-prod-lakehouse-ws/tmp": ["tmp/1.parquet"]},
        ),
    }
    report = teardown.teardown_owner(cfg, "run1", dry_run=False, ledger_path=lpath, clients=clients)
    assert len(report.deleted) == 13
    assert len(report.failed) == 1
    assert "acme-lakehouse-prod" not in report.failed[0]
    assert "acm***od" in report.failed[0]
    assert report.remaining_active == 1
    assert len(ledger.active_resources(owner_tag="run2", ledger_path=lpath)) == 1

    # Follow-up retry after transient failure succeeds and clears remaining_active to 0.
    retry_events: list[tuple[str, str]] = []
    retry_report = teardown.teardown_owner(
        cfg,
        "run1",
        dry_run=False,
        ledger_path=lpath,
        clients={**clients, "bq": RecordingBqSpy(events=retry_events)},
    )
    assert retry_report.failed == []
    assert retry_report.deleted == ["bq_table:acme-lakehouse-prod.ds1.t_fail"]
    assert retry_report.remaining_active == 0
    assert len(ledger.active_resources(owner_tag="run2", ledger_path=lpath)) == 1

    kinds_order = [k for k, _ in events]
    assert kinds_order.index("model_armor_template") < kinds_order.index("dlp_template")
    assert kinds_order.index("dlp_template") < kinds_order.index("dataplex_entry")
    assert kinds_order.index("dataplex_entry") < kinds_order.index("bq_routine")
    assert kinds_order.index("bq_table") < kinds_order.index("bq_dataset")
    assert kinds_order.index("bq_dataset") < kinds_order.index("gcs_delete")

    # Refuse live teardown with placeholder project when no clients are injected
    bad_lpath = tmp_path / "bad_td.json"
    ledger.record_resource("bq_table", "my-project-id.ds.t", owner_tag="x", ledger_path=bad_lpath)
    bad_rep = teardown.teardown_all(config.LakehouseConfig(), dry_run=False, ledger_path=bad_lpath)
    assert len(bad_rep.failed) == 1


def test_cli_print_plan_sql_dry_run_and_exec_tags(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "acme-lakehouse-prod")
    good_sql = tmp_path / "good.sql"
    good_sql.write_text("SELECT 1 FROM `${PROJECT_ID}.${BQ_DATASET}.orders`;\n", encoding="utf-8")
    bad_sql = tmp_path / "bad.sql"
    bad_sql.write_text(f"SELECT '{'gemini-' + '2.5-' + 'flash'}';\n", encoding="utf-8")

    rc_ok = cli.run_lesson_cli(
        lesson_id="01.1",
        title="Foundations",
        exec_tag="LIVE-CORE",
        steps=[("Plan", "Inspect archetypes")],
        argv=["--print-plan"],
        sql_path=good_sql,
    )
    out = capsys.readouterr().out
    assert rc_ok == 0 and "PASS" in out and "acm***od" in out

    rc_bad = cli.run_lesson_cli(
        lesson_id="01.1",
        title="Foundations",
        exec_tag="LIVE-CORE",
        steps=[("Plan", "Inspect")],
        argv=["--dry-run"],
        sql_path=bad_sql,
    )
    assert rc_bad == 1
    capsys.readouterr()

    assert (
        cli.run_lesson_cli(
            lesson_id="06.2",
            title="Composer",
            exec_tag="LIVE-OPT-IN",
            steps=[("Check", "Validate DAG")],
            argv=["--sql-dry-run"],
        )
        == 0
    )
    ran: list[str] = []
    assert (
        cli.run_lesson_cli(
            lesson_id="07.1",
            title="Borderless",
            exec_tag="LIVE-EXTERNAL",
            steps=[("Check", "Validate contract")],
            argv=[],
            live_runner=lambda c: (ran.append(c.region), 0)[1],
        )
        == 0
    )
    assert ran == ["us-central1"] and "[PREREQUISITE NOTICE]" in capsys.readouterr().out

    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "my-project-id")
    assert (
        cli.run_lesson_cli(
            lesson_id="01.1",
            title="Foundations",
            exec_tag="LIVE-CORE",
            steps=[("Run", "Live")],
            argv=[],
        )
        == 2
    )


# ---------------------------------------------------------------------------
# 13. `data/generate_fixtures.py` & `infra/{bootstrap,teardown}_lakehouse.py`
# ---------------------------------------------------------------------------


def test_generate_fixtures_deterministic_zero_pii_and_small_files(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    gen_mod = importlib.import_module("data.generate_fixtures")
    dir_a = tmp_path / "run_a"
    dir_b = tmp_path / "run_b"

    man_a = gen_mod.generate_all_fixtures(dir_a, seed=42, rows=20, small_files=4)
    man_b = gen_mod.generate_all_fixtures(dir_b, seed=42, rows=20, small_files=4)
    assert man_a["synthetic_only"] is True
    assert man_a["small_files_written"] == 4
    assert man_a["files"] == man_b["files"]
    assert (dir_a / "customers.csv").read_bytes() == (dir_b / "customers.csv").read_bytes()
    assert (dir_a / "orders.jsonl").read_bytes() == (dir_b / "orders.jsonl").read_bytes()
    assert len(list((dir_a / "small_files").glob("*.parquet"))) == 4

    csv_lines = (dir_a / "customers.csv").read_text(encoding="utf-8").splitlines()[1:]
    assert all("@acme.example.com" in line for line in csv_lines)

    with pytest.raises(ValueError):
        gen_mod.generate_all_fixtures(tmp_path / "bad", rows=0)

    cli_dir = tmp_path / "cli_out"
    rc = gen_mod.main(["--output-dir", str(cli_dir), "--rows", "10", "--json"])
    assert rc == 0 and json.loads(capsys.readouterr().out)["rows_per_fact_table"] == 10


def test_infra_bootstrap_and_teardown_dry_run_non_mutating(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    lpath = tmp_path / "dry_ledger.json"
    monkeypatch.setenv("LAKEHOUSE_LAB_LEDGER_PATH", str(lpath))
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "acme-lakehouse-prod")

    rc_b = bootstrap_lakehouse.main(["--dry-run", "--project", "acme-lakehouse-prod"])
    out_b = capsys.readouterr().out
    assert rc_b == 0
    assert "acme-lakehouse-prod" not in out_b
    parsed_b = json.loads(out_b)
    assert parsed_b["dry_run"] is True and parsed_b["floor_settings_mutated"] is False
    assert not lpath.exists() and not lpath.with_name(f"{lpath.name}.lock").exists()

    rc_t = teardown_lakehouse.main(["--dry-run", "--project", "acme-lakehouse-prod"])
    out_t = capsys.readouterr().out
    assert rc_t == 0 and out_t.strip().splitlines()[-1] == "remaining_active: 0"
    assert not lpath.exists() and not lpath.with_name(f"{lpath.name}.lock").exists()

    ledger.record_resource("bq_table", "acme-lakehouse-prod.ds.t1", owner_tag="o1", ledger_path=lpath)
    ledger.record_resource("bq_table", "acme-lakehouse-prod.ds.t2", owner_tag="o1", ledger_path=lpath)
    before = lpath.read_text(encoding="utf-8")
    rc_t2 = teardown_lakehouse.main(["--dry-run", "--ledger-path", str(lpath)])
    assert rc_t2 == 0 and "remaining_active: 2" in capsys.readouterr().out
    assert lpath.read_text(encoding="utf-8") == before


def test_infra_bootstrap_to_teardown_recording_spy_roundtrip(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import google.auth

    monkeypatch.setattr(
        google.auth,
        "default",
        lambda **_kw: (OfflineCredentials(valid=True), "acme-lakehouse-prod"),
    )
    lpath = tmp_path / "roundtrip_ledger.json"
    events: list[tuple[str, str]] = []
    http_spy = RecordingHttpSession(get_status=404, post_status=201, delete_status=200, events=events)
    dlp_spy = NonceDlpSpy(events, template_exists=False)
    armor_spy = ModelArmorSpy(events, template_exists=False)
    bq_spy = RecordingBqSpy(events=events)

    boot = bootstrap_lakehouse.run_bootstrap(
        project="acme-lakehouse-prod",
        region="us-central1",
        owner_tag="e2e-rt",
        dry_run=False,
        ledger_path=lpath,
        session=http_spy,
        dlp_client=dlp_spy,
        armor_client=armor_spy,
        bq_client=bq_spy,
    )
    assert boot["dry_run"] is False
    assert boot["floor_settings_mutated"] is False
    assert armor_spy.floor_setting_calls == 0
    assert all(c["headers"].get("x-goog-user-project") == "acme-lakehouse-prod" for c in http_spy.calls)
    assert all(q["job_config"].maximum_bytes_billed >= config.MIN_BYTES_BILLED for q in bq_spy.queries)
    created_active = ledger.active_resources(owner_tag="e2e-rt", ledger_path=lpath)
    assert len(created_active) >= 9

    td = teardown_lakehouse.run_teardown(
        project="acme-lakehouse-prod",
        region="us-central1",
        teardown_all_owners=True,
        dry_run=False,
        ledger_path=lpath,
        clients={
            "session": http_spy,
            "dlp": dlp_spy,
            "model_armor": armor_spy,
            "bq": bq_spy,
        },
    )
    assert td["failed"] == []
    assert td["remaining_active"] == 0
    assert len(td["deleted"]) == len(created_active)
    assert ledger.list_resources(ledger_path=lpath) == []

    ma_idx = next(i for i, (k, _) in enumerate(events) if k == "model_armor_template")
    dlp_idx = next(i for i, (k, _) in enumerate(events) if k == "dlp_template")
    ns_idx = next(i for i, (k, u) in enumerate(events) if k == "rest_delete" and "/namespaces/" in u)
    cat_idx = next(i for i, (k, u) in enumerate(events) if k == "rest_delete" and "/extensions/" in u)
    assert ma_idx < dlp_idx < ns_idx < cat_idx


def test_infra_bootstrap_existing_model_armor_not_recorded_in_ledger(
    tmp_path: Path,
) -> None:
    """Regression: pre-existing Model Armor template (`created=False`) stays untracked."""
    from _lakehouse_test_helpers import DlpOrderSpy, ModelArmorOrderSpy

    lpath = tmp_path / "existing_ma_ledger.json"
    dlp_spy = DlpOrderSpy(template_exists=True)
    armor_spy = ModelArmorOrderSpy(template_exists=True)

    summary = bootstrap_lakehouse.run_bootstrap(
        project="acme-lakehouse-prod",
        region="us-central1",
        owner_tag="existing-check",
        dry_run=False,
        skip_catalog=True,
        skip_knowledge_catalog=True,
        skip_sql=True,
        ledger_path=lpath,
        dlp_client=dlp_spy,
        armor_client=armor_spy,
    )
    assert summary["resources"]["dlp_template"]["status"] == "existing"
    assert summary["resources"]["model_armor_template"]["status"] == "existing"
    assert summary["floor_settings_mutated"] is False
    assert armor_spy.floor_setting_calls == 0
    assert ledger.list_resources(kind="dlp_template", ledger_path=lpath) == []
    assert ledger.list_resources(kind="model_armor_template", ledger_path=lpath) == []

