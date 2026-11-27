# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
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
"""Unit tests for `adk_lab.config`, `adk_lab.sanitizer`, and `adk_lab.preflight`."""

from __future__ import annotations

import time
import warnings
from pathlib import Path
from typing import Any

import pytest
from adk_lab.config import (
    GLOBAL_ENDPOINT_MODELS,
    REGIONAL_ENDPOINT_MODELS,
    AdkLabConfig,
    is_placeholder_project,
    load_dotenv_file,
    mask_identifier,
    resolve_model_location,
)
from adk_lab.preflight import AdkPreflightError, verify_gcp_preflight
from adk_lab.preflight import main as preflight_main
from adk_lab.sanitizer import sanitize_dict, sanitize_text


def test_dotenv_loader_skips_env_example_and_loads_real_env(tmp_path: Path) -> None:
    example_file = tmp_path / ".env.example"
    example_file.write_text("GOOGLE_CLOUD_PROJECT=acme-live-demo-01\n", encoding="utf-8")
    assert load_dotenv_file(env_path=example_file) == {}

    real_env = tmp_path / ".env"
    real_env.write_text(
        'export GOOGLE_CLOUD_PROJECT="acme-live-demo-01"\n'
        "GOOGLE_CLOUD_LOCATION=us-central1\n"
        "GEMINI_MODEL=gemini-3.8-flash\n"
        "ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false\n",
        encoding="utf-8",
    )
    loaded = load_dotenv_file(env_path=real_env)
    assert loaded["GOOGLE_CLOUD_PROJECT"] == "acme-live-demo-01"
    assert loaded["GEMINI_MODEL"] == "gemini-3.8-flash"


def test_placeholder_rejection_and_mask_identifier() -> None:
    import adk_lab

    assert is_placeholder_project("")
    assert is_placeholder_project("my-project-id")
    assert is_placeholder_project("my_project_id")
    assert is_placeholder_project("your_project_id")
    assert is_placeholder_project("<your-project-id>")
    assert not is_placeholder_project("acme-live-demo-01")

    assert mask_identifier("acme-live-demo-01") == "acm***01"
    assert mask_identifier("short") == "***"
    assert mask_identifier("my-project-id") == "my-project-id"
    assert sorted(adk_lab.__all__) == sorted(adk_lab._EXPORT_MAP)


def test_apply_warning_free_env_avoids_adk_215_deprecation(monkeypatch: pytest.MonkeyPatch) -> None:
    from google.adk.utils.env_utils import is_enterprise_mode_enabled

    cfg = AdkLabConfig.from_env(environ={"GOOGLE_CLOUD_PROJECT": "acme-live-demo-01"})
    assert cfg.gemini_model == "gemini-3.8-flash"
    assert cfg.location == "us-central1"
    assert cfg.capture_message_content_in_spans is False
    assert cfg.use_enterprise is True

    monkeypatch.delenv("GOOGLE_GENAI_USE_ENTERPRISE", raising=False)
    monkeypatch.delenv("GOOGLE_GENAI_USE_VERTEXAI", raising=False)
    monkeypatch.delenv("ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS", raising=False)
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    monkeypatch.delenv("GOOGLE_CLOUD_LOCATION", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    applied = cfg.apply_warning_free_env()

    assert applied["GOOGLE_GENAI_USE_ENTERPRISE"] == "TRUE"
    assert applied["GOOGLE_GENAI_USE_VERTEXAI"] == "TRUE"
    assert applied["ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS"] == "false"

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        enabled = is_enterprise_mode_enabled()

    dep_warnings = [w for w in caught if issubclass(w.category, DeprecationWarning)]
    assert enabled is True
    assert dep_warnings == []


def test_resolve_model_location_and_config_resource_region() -> None:
    for global_model in GLOBAL_ENDPOINT_MODELS:
        assert resolve_model_location(global_model, "us-central1") == "global"
        assert resolve_model_location(global_model, "europe-west4") == "global"
        assert resolve_model_location(global_model, "global") == "global"

    for regional_model in REGIONAL_ENDPOINT_MODELS:
        assert resolve_model_location(regional_model, "us-central1") == "us-central1"
        assert resolve_model_location(regional_model, "europe-west4") == "europe-west4"
        assert resolve_model_location(regional_model, "global") == "us-central1"
        assert resolve_model_location(regional_model, "global", resource_region="europe-west4") == "europe-west4"
        assert resolve_model_location(regional_model, "global", resource_region="global") == "us-central1"

    assert resolve_model_location("custom-vertex-model", "us-central1") == "us-central1"
    assert resolve_model_location("publishers/google/models/gemini-3.8-flash", "us-central1") == "global"

    default_cfg = AdkLabConfig.from_env(environ={})
    assert default_cfg.location == "us-central1"
    assert default_cfg.resource_region == "us-central1"
    assert default_cfg.region == "us-central1"
    assert default_cfg.GOOGLE_CLOUD_REGION == "us-central1"
    assert default_cfg.vertex_model_location == "global"
    assert default_cfg.model_location("gemini-3.8-live") == "us-central1"

    global_cfg = AdkLabConfig.from_env(environ={"GOOGLE_CLOUD_LOCATION": "global"})
    assert global_cfg.location == "global"
    assert global_cfg.resource_region == "us-central1"
    assert global_cfg.model_location("gemini-3.8-flash") == "global"
    assert global_cfg.model_location("gemini-3.8-live") == "us-central1"

    eu_cfg = AdkLabConfig.from_env(
        environ={"GOOGLE_CLOUD_LOCATION": "global", "GOOGLE_CLOUD_REGION": "europe-west4"}
    )
    assert eu_cfg.location == "global"
    assert eu_cfg.resource_region == "europe-west4"
    assert eu_cfg.model_location("gemini-3.8-live") == "europe-west4"

    adk_reg_cfg = AdkLabConfig.from_env(
        environ={"GOOGLE_CLOUD_LOCATION": "global", "ADK_LAB_REGION": "us-east1"}
    )
    assert adk_reg_cfg.resource_region == "us-east1"
    assert adk_reg_cfg.model_location("gemini-3.8-live") == "us-east1"


def test_sanitizer_masks_sensitive_values_and_preserves_public_projects() -> None:
    live_proj = "acme-live-demo-01"
    corp_email = "alice@" + "google" + ".com"
    cloudtop_host = "devbox-01.c." + "googlers" + ".com"
    internal_mirror = "pypi-mirror.pkg." + "g" + "oog"
    internal_go = "go" + "/my-doc"
    internal_bug = "b" + "/123456789"
    internal_cl = "c" + "l/987654321"
    workstation_dir = "/" + "usr/local/" + "google/home/alice/repo"
    oauth_tok = "ya" + "29.a0AfH6SMBxVerySecretTokenValue123456"
    api_key = "AI" + "zaSyDemoSecretKeyValue1234567890"
    gh_pat = "ghp_" + "AbCdEfGhIjKlMnOpQrStUvWxYz123456"
    proj_num_path = "projects/" + "123456" + "789012/locations/us-central1"
    raw = (
        f"project={live_proj} path=projects/{live_proj}/datasets/adk_workshop "
        f"num={proj_num_path} "
        f"sa=agent-sa@{live_proj}.iam.gserviceaccount.com "
        f"email={corp_email} token={oauth_tok} key={api_key} pat={gh_pat} "
        f"billing=billingAccounts/01AB23-45CD67-89EF01 "
        f"host={cloudtop_host} mirror={internal_mirror} "
        f"links={internal_go} {internal_bug} {internal_cl} "
        f"dir={workstation_dir} "
        "api=https://aiplatform.googleapis.com/v1/a/b/123456 "
        "public=projects/bigquery-public-data/datasets/thelook_ecommerce "
        "safe=projects/my-project-id/locations/us-central1"
    )

    cleaned = sanitize_text(raw, project_id=live_proj)
    assert live_proj not in cleaned
    assert corp_email not in cleaned
    assert oauth_tok not in cleaned
    assert api_key not in cleaned
    assert gh_pat not in cleaned
    assert cloudtop_host not in cleaned
    assert internal_mirror not in cleaned
    assert internal_go not in cleaned
    assert internal_bug not in cleaned
    assert internal_cl not in cleaned
    assert workstation_dir not in cleaned
    assert "123456" + "789012" not in cleaned
    assert "01AB23-45CD67-89EF01" not in cleaned
    assert ("projects/" + "0" * 12) in cleaned
    assert "https://aiplatform.googleapis.com/v1/a/b/123456" in cleaned
    assert "projects/bigquery-public-data/datasets/thelook_ecommerce" in cleaned
    assert "projects/my-project-id/locations/us-central1" in cleaned
    assert "[REDACTED_TOKEN]" in cleaned
    assert "[REDACTED_API_KEY]" in cleaned
    assert "[REDACTED_EMAIL]" in cleaned
    assert "[REDACTED_INTERNAL_LINK]" in cleaned

    nested = sanitize_dict({"proj": live_proj, "items": [oauth_tok]}, project_id=live_proj, mode="mask")
    assert nested["proj"] == "acm***01"
    assert nested["items"] == ["[REDACTED_TOKEN]"]

    glued_raw = (
        f"prefix{api_key} token_{gh_pat} "
        f"http://{internal_go} https://{internal_bug} https://{internal_cl} "
        "https://example.com/go/public-doc https://aiplatform.googleapis.com/v1/a/b/123456"
    )
    glued_cleaned = sanitize_text(glued_raw)
    assert api_key not in glued_cleaned
    assert gh_pat not in glued_cleaned
    assert internal_go not in glued_cleaned
    assert internal_bug not in glued_cleaned
    assert internal_cl not in glued_cleaned
    assert "http://" + "go/" not in glued_cleaned
    assert "https://" + "b/" not in glued_cleaned
    assert "https://" + "c" + "l/" not in glued_cleaned
    assert "[REDACTED_API_KEY]" in glued_cleaned
    assert "[REDACTED_TOKEN]" in glued_cleaned
    assert glued_cleaned.count("[REDACTED_INTERNAL_LINK]") == 3
    assert "https://example.com/go/public-doc" in glued_cleaned
    assert "https://aiplatform.googleapis.com/v1/a/b/123456" in glued_cleaned


def test_from_env_explicit_environ_ignores_cwd_dotenv(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for var in (
        "GOOGLE_CLOUD_PROJECT",
        "PROJECT_ID",
        "GCP_PROJECT_ID",
        "CLOUDSDK_CORE_PROJECT",
        "DOTENV_PATH",
    ):
        monkeypatch.delenv(var, raising=False)
    (tmp_path / ".env").write_text("GOOGLE_CLOUD_PROJECT=cwd-leak-proj-99\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    isolated = AdkLabConfig.from_env(environ={})
    assert isolated.project_id == ""

    from_default = AdkLabConfig.from_env(environ=None)
    assert from_default.project_id == "cwd-leak-proj-99"


def test_preflight_exits_code_2_without_credentials_and_exits_0_offline(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    monkeypatch.delenv("PROJECT_ID", raising=False)
    monkeypatch.delenv("GCP_PROJECT_ID", raising=False)
    monkeypatch.delenv("CLOUDSDK_CORE_PROJECT", raising=False)
    monkeypatch.delenv("DOTENV_PATH", raising=False)

    exit_code = preflight_main([])
    captured = capsys.readouterr()
    assert exit_code == 2
    assert "GOOGLE_CLOUD_PROJECT" in captured.err
    assert "--offline" in captured.err

    offline_code = preflight_main(["--offline"])
    offline_out = capsys.readouterr()
    assert offline_code == 0
    assert "[offline]" in offline_out.out


def test_preflight_masks_project_id_and_handles_http_and_refresh_errors(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import google.auth
    import google.auth.transport.requests as req_mod
    import requests
    from google.auth.exceptions import RefreshError

    class _FakeResp:
        def __init__(self, status_code: int, payload: dict[str, Any], text: str = "") -> None:
            self.status_code = status_code
            self._payload = payload
            self.text = text

        def json(self) -> dict[str, Any]:
            return self._payload

    class _FakeSession:
        def __init__(self, _creds: Any) -> None:
            self.calls: list[tuple[str, str]] = []

        def get(self, url: str, **_kwargs: Any) -> _FakeResp:
            self.calls.append(("GET", url))
            if "serviceusage.googleapis.com" in url:
                return _FakeResp(200, {"state": "ENABLED"})
            return _FakeResp(404, {}, text="unexpected GET")

        def post(self, url: str, **_kwargs: Any) -> _FakeResp:
            self.calls.append(("POST", url))
            if "missing-model" in url:
                return _FakeResp(404, {}, text="not found")
            return _FakeResp(200, {"totalTokens": 1})

    monkeypatch.setattr(google.auth, "default", lambda scopes=None: (object(), "acme-live-demo-01"))
    monkeypatch.setattr(req_mod, "AuthorizedSession", _FakeSession)

    cfg = verify_gcp_preflight(
        required_apis=("aiplatform.googleapis.com",),
        check_live_apis=True,
        check_models=("gemini-3.8-flash",),
        environ={"GOOGLE_CLOUD_PROJECT": "acme-live-demo-01", "GOOGLE_CLOUD_LOCATION": "us-central1"},
    )
    assert cfg.masked_project_id == "acm***01"

    with pytest.raises(AdkPreflightError) as exc_info:
        verify_gcp_preflight(
            required_apis=(),
            check_live_apis=False,
            check_models=("missing-model",),
            environ={"GOOGLE_CLOUD_PROJECT": "acme-live-demo-01", "GOOGLE_CLOUD_LOCATION": "us-central1"},
        )
    assert exc_info.value.exit_code == 2
    assert "acme-live-demo-01" not in str(exc_info.value)
    assert "acm***01" in str(exc_info.value)

    class _RefreshErrorSession:
        def __init__(self, _creds: Any) -> None:
            pass

        def get(self, url: str, **_kwargs: Any) -> Any:
            raise RefreshError(f"Reauthentication needed for {url}")

        def post(self, url: str, **_kwargs: Any) -> Any:
            raise RefreshError(f"Reauthentication needed for {url}")

    monkeypatch.setattr(req_mod, "AuthorizedSession", _RefreshErrorSession)
    with pytest.raises(AdkPreflightError) as ref_exc:
        verify_gcp_preflight(
            required_apis=("aiplatform.googleapis.com",),
            check_live_apis=True,
            environ={"GOOGLE_CLOUD_PROJECT": "live-secret-proj-42", "GOOGLE_CLOUD_LOCATION": "us-central1"},
        )
    assert ref_exc.value.exit_code == 2
    assert "live-secret-proj-42" not in str(ref_exc.value)
    assert "liv***42" in str(ref_exc.value)
    assert "gcloud auth application-default login" in ref_exc.value.hint

    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "live-secret-proj-42")
    monkeypatch.setenv("GOOGLE_CLOUD_LOCATION", "us-central1")
    rc_refresh = preflight_main([])
    err_refresh = capsys.readouterr().err
    assert rc_refresh == 2
    assert "live-secret-proj-42" not in err_refresh
    assert "liv***42" in err_refresh
    assert "gcloud auth application-default login" in err_refresh

    class _ConnErrorSession:
        def __init__(self, _creds: Any) -> None:
            pass

        def post(self, url: str, **_kwargs: Any) -> Any:
            raise requests.ConnectionError(f"Connection reset for {url}")

    monkeypatch.setattr(req_mod, "AuthorizedSession", _ConnErrorSession)
    with pytest.raises(AdkPreflightError) as conn_exc:
        verify_gcp_preflight(
            required_apis=(),
            check_live_apis=False,
            check_models=("gemini-3.8-flash",),
            environ={"GOOGLE_CLOUD_PROJECT": "live-secret-proj-42", "GOOGLE_CLOUD_LOCATION": "us-central1"},
        )
    assert conn_exc.value.exit_code == 2
    assert "live-secret-proj-42" not in str(conn_exc.value)
    assert "liv***42" in str(conn_exc.value)
    assert "gcloud auth application-default login" in conn_exc.value.hint


def test_preflight_probe_models_count_tokens_embedding_and_global_vs_regional_routing(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import google.auth
    import google.auth.transport.requests as req_mod

    class _FakeResp:
        def __init__(self, status_code: int, payload: dict[str, Any] | None = None, text: str = "") -> None:
            self.status_code = status_code
            self._payload = payload or {}
            self.text = text

        def json(self) -> dict[str, Any]:
            return self._payload

    recorded: list[dict[str, Any]] = []

    class _RoutingSession:
        def __init__(self, creds: Any) -> None:
            self.credentials = creds

        def get(self, url: str, **kwargs: Any) -> _FakeResp:
            recorded.append({"method": "GET", "url": url, "headers": dict(kwargs.get("headers") or {})})
            if "serviceusage.googleapis.com" in url:
                return _FakeResp(200, {"state": "ENABLED"})
            if url == "https://aiplatform.googleapis.com/v1beta1/publishers/google/models/gemini-embedding-2":
                return _FakeResp(200, {"name": "publishers/google/models/gemini-embedding-2"})
            return _FakeResp(404, text="not found")

        def post(self, url: str, **kwargs: Any) -> _FakeResp:
            recorded.append({
                "method": "POST",
                "url": url,
                "headers": dict(kwargs.get("headers") or {}),
                "json": kwargs.get("json"),
            })
            if url.endswith("/models/gemini-embedding-2:countTokens"):
                return _FakeResp(
                    400,
                    text="CountTokens for embedding model gemini-embedding-2 is not supported.",
                )
            if url.endswith(":countTokens"):
                return _FakeResp(200, {"totalTokens": 1})
            return _FakeResp(404, text="unexpected path")

    monkeypatch.setattr(google.auth, "default", lambda scopes=None: (object(), "acme-live-demo-01"))
    monkeypatch.setattr(req_mod, "AuthorizedSession", _RoutingSession)

    # 1. location=us-central1: global models probe global, live model probes us-central1, embedding falls back to v1beta1 GET
    verify_gcp_preflight(
        required_apis=(),
        check_live_apis=False,
        check_models=(
            "gemini-3.8-flash",
            "gemini-3.5-flash-lite",
            "gemini-4-argon",
            "gemini-embedding-2",
            "gemini-3.8-live",
        ),
        environ={"GOOGLE_CLOUD_PROJECT": "acme-live-demo-01", "GOOGLE_CLOUD_LOCATION": "us-central1"},
    )
    assert [r["method"] for r in recorded] == ["POST", "POST", "POST", "POST", "GET", "POST"]
    for idx, model in enumerate(("gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-4-argon", "gemini-embedding-2")):
        call = recorded[idx]
        assert call["url"] == (
            "https://aiplatform.googleapis.com/v1/projects/acme-live-demo-01"
            f"/locations/global/publishers/google/models/{model}:countTokens"
        )
        assert call["headers"]["x-goog-user-project"] == "acme-live-demo-01"
        assert call["headers"]["Content-Type"] == "application/json"
        assert call["json"] == {"contents": [{"role": "user", "parts": [{"text": "ping"}]}]}
    assert recorded[4]["url"] == (
        "https://aiplatform.googleapis.com/v1beta1/publishers/google/models/gemini-embedding-2"
    )
    assert recorded[5]["url"] == (
        "https://us-central1-aiplatform.googleapis.com/v1/projects/acme-live-demo-01"
        "/locations/us-central1/publishers/google/models/gemini-3.8-live:countTokens"
    )

    # 2. location=global (default region): flash -> global, live -> us-central1
    recorded.clear()
    verify_gcp_preflight(
        required_apis=(),
        check_live_apis=False,
        check_models=("gemini-3.8-flash", "gemini-3.8-live"),
        environ={"GOOGLE_CLOUD_PROJECT": "acme-live-demo-01", "GOOGLE_CLOUD_LOCATION": "global"},
    )
    assert recorded[0]["url"].startswith("https://aiplatform.googleapis.com/v1/projects/acme-live-demo-01/locations/global/")
    assert recorded[1]["url"].startswith(
        "https://us-central1-aiplatform.googleapis.com/v1/projects/acme-live-demo-01/locations/us-central1/"
    )

    # 3. location=global + GOOGLE_CLOUD_REGION=europe-west4: flash -> global, live -> europe-west4
    recorded.clear()
    verify_gcp_preflight(
        required_apis=(),
        check_live_apis=False,
        check_models=("gemini-3.8-flash", "gemini-3.8-live"),
        environ={
            "GOOGLE_CLOUD_PROJECT": "acme-live-demo-01",
            "GOOGLE_CLOUD_LOCATION": "global",
            "GOOGLE_CLOUD_REGION": "europe-west4",
        },
    )
    assert recorded[0]["url"].startswith("https://aiplatform.googleapis.com/v1/projects/acme-live-demo-01/locations/global/")
    assert recorded[1]["url"].startswith(
        "https://europe-west4-aiplatform.googleapis.com/v1/projects/acme-live-demo-01/locations/europe-west4/"
    )

    # 4. CLI output shows masked project ID and per-model endpoints
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "acme-live-demo-01")
    monkeypatch.setenv("GOOGLE_CLOUD_LOCATION", "us-central1")
    monkeypatch.delenv("GOOGLE_CLOUD_REGION", raising=False)
    rc = preflight_main(["--skip-live-apis", "--models", "gemini-3.8-flash,gemini-3.8-live"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "acme-live-demo-01" not in out
    assert "acm***01" in out
    assert "gemini-3.8-flash (global)" in out
    assert "gemini-3.8-live (us-central1)" in out


def test_preflight_probe_models_failure_modes_and_bearer_token_sanitization(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace

    import google.auth
    import google.auth.transport.requests as req_mod

    oauth_secret = "ya" + "29.SecretLiveBearerToken987654321"
    opaque_secret = "opaque-session-bearer-token-999"

    class _FakeResp:
        def __init__(self, status_code: int, text: str = "") -> None:
            self.status_code = status_code
            self.text = text

    class _ScenarioSession:
        post_status: int = 404
        post_text: str = ""
        get_status: int = 404
        get_text: str = ""
        get_called: bool = False

        def __init__(self, creds: Any) -> None:
            self.credentials = creds

        def post(self, _url: str, **_kwargs: Any) -> _FakeResp:
            return _FakeResp(self.post_status, self.post_text)

        def get(self, _url: str, **_kwargs: Any) -> _FakeResp:
            type(self).get_called = True
            return _FakeResp(self.get_status, self.get_text)

    fake_creds = SimpleNamespace(token=opaque_secret)
    monkeypatch.setattr(google.auth, "default", lambda scopes=None: (fake_creds, "live-secret-proj-42"))
    monkeypatch.setattr(req_mod, "AuthorizedSession", _ScenarioSession)
    env = {"GOOGLE_CLOUD_PROJECT": "live-secret-proj-42", "GOOGLE_CLOUD_LOCATION": "us-central1"}

    # 1. Embedding 400 + secondary v1beta1 GET returning 404 -> FAIL
    _ScenarioSession.post_status = 400
    _ScenarioSession.post_text = "CountTokens for embedding model gemini-embedding-2 unsupported"
    _ScenarioSession.get_status = 404
    _ScenarioSession.get_text = "not found"
    _ScenarioSession.get_called = False
    with pytest.raises(AdkPreflightError) as emb_404:
        verify_gcp_preflight(required_apis=(), check_live_apis=False, check_models=("gemini-embedding-2",), environ=env)
    assert _ScenarioSession.get_called is True
    assert emb_404.value.exit_code == 2
    assert "live-secret-proj-42" not in str(emb_404.value)
    assert "liv***42" in str(emb_404.value)

    # 2. Embedding 400 + secondary v1beta1 GET returning 403 -> FAIL
    _ScenarioSession.get_status = 403
    _ScenarioSession.get_called = False
    with pytest.raises(AdkPreflightError) as emb_403:
        verify_gcp_preflight(required_apis=(), check_live_apis=False, check_models=("gemini-embedding-2",), environ=env)
    assert _ScenarioSession.get_called is True
    assert emb_403.value.exit_code == 2
    assert "HTTP 403" in str(emb_403.value)
    assert "live-secret-proj-42" not in str(emb_403.value)

    # 3. Unexpected 400 on non-embedding model MUST NOT trigger v1beta1 GET and MUST sanitize secrets
    _ScenarioSession.post_status = 400
    _ScenarioSession.post_text = (
        f"Invalid payload for live-secret-proj-42 with token={oauth_secret} and {opaque_secret}"
    )
    _ScenarioSession.get_called = False
    with pytest.raises(AdkPreflightError) as bad_400:
        verify_gcp_preflight(required_apis=(), check_live_apis=False, check_models=("gemini-3.8-flash",), environ=env)
    assert _ScenarioSession.get_called is False
    assert bad_400.value.exit_code == 2
    err_str = str(bad_400.value)
    assert "live-secret-proj-42" not in err_str
    assert oauth_secret not in err_str
    assert opaque_secret not in err_str
    assert "liv***42" in err_str

    # 4. 404, 403, 401, and 500 -> ALL FAIL with exit_code=2 and zero secret leak
    for status_code in (404, 403, 401, 500):
        _ScenarioSession.post_status = status_code
        _ScenarioSession.post_text = f"Failure on live-secret-proj-42 bearer {oauth_secret} {opaque_secret}"
        _ScenarioSession.get_called = False
        with pytest.raises(AdkPreflightError) as exc_info:
            verify_gcp_preflight(
                required_apis=(),
                check_live_apis=False,
                check_models=("gemini-3.8-flash",),
                environ=env,
            )
        assert _ScenarioSession.get_called is False
        assert exc_info.value.exit_code == 2
        msg = str(exc_info.value)
        assert "live-secret-proj-42" not in msg
        assert oauth_secret not in msg
        assert opaque_secret not in msg


def test_preflight_sanitizes_lazily_refreshed_and_rotated_bearer_tokens(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace

    import google.auth
    import google.auth.transport.requests as req_mod
    import requests

    lazy_secret = "opaque-lazily-refreshed-bearer-secret-777"
    old_secret = "opaque-pre-rotation-bearer-secret-111"
    rotated_secret = "opaque-post-rotation-bearer-secret-222"

    class _FakeResp:
        def __init__(self, status_code: int, text: str = "") -> None:
            self.status_code = status_code
            self.text = text

    class _LazySession:
        mode: str = "post_500"

        def __init__(self, creds: Any) -> None:
            self.credentials = creds

        def post(self, _url: str, **_kwargs: Any) -> _FakeResp:
            if self.mode == "post_500":
                self.credentials.token = lazy_secret
                return _FakeResp(
                    500,
                    f"Backend echoed Authorization: Bearer {lazy_secret} for live-secret-proj-42",
                )
            if self.mode == "post_conn":
                self.credentials.token = lazy_secret
                raise requests.ConnectionError(
                    f"Failed with header Bearer {lazy_secret} for live-secret-proj-42"
                )
            if self.mode == "post_rotate_500":
                self.credentials.token = rotated_secret
                return _FakeResp(
                    500,
                    f"Rotated {old_secret} -> {rotated_secret} on live-secret-proj-42",
                )
            return _FakeResp(200, "{}")

        def get(self, _url: str, **_kwargs: Any) -> _FakeResp:
            self.credentials.token = lazy_secret
            if self.mode == "get_500":
                return _FakeResp(
                    500,
                    f"Service Usage echoed Bearer {lazy_secret} for live-secret-proj-42",
                )
            raise requests.ConnectionError(
                f"GET transport failure with Bearer {lazy_secret} for live-secret-proj-42"
            )

    monkeypatch.setattr(req_mod, "AuthorizedSession", _LazySession)
    env = {"GOOGLE_CLOUD_PROJECT": "live-secret-proj-42", "GOOGLE_CLOUD_LOCATION": "us-central1"}

    # 1. creds.token starts None -> populated inside session.post() before HTTP 500
    creds_500 = SimpleNamespace(token=None)
    monkeypatch.setattr(google.auth, "default", lambda scopes=None: (creds_500, "live-secret-proj-42"))
    _LazySession.mode = "post_500"
    with pytest.raises(AdkPreflightError) as exc_500:
        verify_gcp_preflight(
            required_apis=(),
            check_live_apis=False,
            check_models=("gemini-3.8-flash",),
            environ=env,
        )
    assert exc_500.value.exit_code == 2
    msg_500 = str(exc_500.value)
    assert lazy_secret not in msg_500
    assert "live-secret-proj-42" not in msg_500
    assert "[REDACTED_SECRET]" in msg_500

    # 2. creds.token starts None -> populated inside session.post() before ConnectionError
    creds_conn = SimpleNamespace(token=None)
    monkeypatch.setattr(google.auth, "default", lambda scopes=None: (creds_conn, "live-secret-proj-42"))
    _LazySession.mode = "post_conn"
    with pytest.raises(AdkPreflightError) as exc_conn:
        verify_gcp_preflight(
            required_apis=(),
            check_live_apis=False,
            check_models=("gemini-3.8-flash",),
            environ=env,
        )
    assert exc_conn.value.exit_code == 2
    msg_conn = str(exc_conn.value)
    assert lazy_secret not in msg_conn
    assert "live-secret-proj-42" not in msg_conn
    assert "[REDACTED_SECRET]" in msg_conn

    # 3. creds.token starts None -> populated inside session.get() in _probe_required_apis (HTTP 500 & ConnectionError)
    for mode in ("get_500", "get_conn"):
        creds_get = SimpleNamespace(token=None)
        monkeypatch.setattr(
            google.auth,
            "default",
            lambda scopes=None, creds=creds_get: (creds, "live-secret-proj-42"),
        )
        _LazySession.mode = mode
        with pytest.raises(AdkPreflightError) as exc_get:
            verify_gcp_preflight(
                required_apis=("aiplatform.googleapis.com",),
                check_live_apis=True,
                check_models=(),
                environ=env,
            )
        assert exc_get.value.exit_code == 2
        msg_get = str(exc_get.value)
        assert lazy_secret not in msg_get
        assert "live-secret-proj-42" not in msg_get
        assert "[REDACTED_SECRET]" in msg_get

    # 4. Token rotation mid-call redacts both pre-call and post-call tokens
    creds_rot = SimpleNamespace(token=old_secret)
    monkeypatch.setattr(google.auth, "default", lambda scopes=None: (creds_rot, "live-secret-proj-42"))
    _LazySession.mode = "post_rotate_500"
    with pytest.raises(AdkPreflightError) as exc_rot:
        verify_gcp_preflight(
            required_apis=(),
            check_live_apis=False,
            check_models=("gemini-3.8-flash",),
            environ=env,
        )
    assert exc_rot.value.exit_code == 2
    msg_rot = str(exc_rot.value)
    assert old_secret not in msg_rot
    assert rotated_secret not in msg_rot
    assert "live-secret-proj-42" not in msg_rot


def test_preflight_normalizes_publisher_paths_and_case_insensitive_global(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import google.auth
    import google.auth.transport.requests as req_mod
    from adk_lab.preflight import _aiplatform_host

    assert _aiplatform_host("global") == "aiplatform.googleapis.com"
    assert _aiplatform_host("GLOBAL") == "aiplatform.googleapis.com"
    assert _aiplatform_host(" Global ") == "aiplatform.googleapis.com"
    assert _aiplatform_host("US-CENTRAL1") == "us-central1-aiplatform.googleapis.com"
    assert resolve_model_location("custom-vertex-model", "GLOBAL") == "global"
    assert resolve_model_location("gemini-3.8-live", "GLOBAL") == "us-central1"

    class _FakeResp:
        def __init__(self, status_code: int, text: str = "") -> None:
            self.status_code = status_code
            self.text = text

    recorded: list[tuple[str, str]] = []

    class _UrlCaptureSession:
        def __init__(self, creds: Any) -> None:
            self.credentials = creds

        def post(self, url: str, **_kwargs: Any) -> _FakeResp:
            recorded.append(("POST", url))
            if url.endswith("/models/gemini-embedding-2:countTokens"):
                return _FakeResp(400, "CountTokens for embedding model gemini-embedding-2 unsupported")
            return _FakeResp(200, '{"totalTokens": 1}')

        def get(self, url: str, **_kwargs: Any) -> _FakeResp:
            recorded.append(("GET", url))
            return _FakeResp(200, '{"name": "publishers/google/models/gemini-embedding-2"}')

    monkeypatch.setattr(google.auth, "default", lambda scopes=None: (object(), "acme-live-demo-01"))
    monkeypatch.setattr(req_mod, "AuthorizedSession", _UrlCaptureSession)

    global_models_base = (
        "https://aiplatform.googleapis.com/v1/projects/acme-live-demo-01"
        "/locations/global/publishers/google/models"
    )

    # Full publisher paths must not double-prefix publishers/google/models/
    verify_gcp_preflight(
        required_apis=(),
        check_live_apis=False,
        check_models=(
            "publishers/google/models/gemini-3.8-flash",
            "publishers/google/models/gemini-embedding-2",
        ),
        environ={"GOOGLE_CLOUD_PROJECT": "acme-live-demo-01", "GOOGLE_CLOUD_LOCATION": "us-central1"},
    )
    assert recorded == [
        ("POST", f"{global_models_base}/gemini-3.8-flash:countTokens"),
        ("POST", f"{global_models_base}/gemini-embedding-2:countTokens"),
        ("GET", "https://aiplatform.googleapis.com/v1beta1/publishers/google/models/gemini-embedding-2"),
    ]

    # Uppercase GOOGLE_CLOUD_LOCATION=GLOBAL resolves to canonical global host and path
    recorded.clear()
    verify_gcp_preflight(
        required_apis=(),
        check_live_apis=False,
        check_models=("custom-model",),
        environ={"GOOGLE_CLOUD_PROJECT": "acme-live-demo-01", "GOOGLE_CLOUD_LOCATION": "GLOBAL"},
    )
    assert recorded == [
        ("POST", f"{global_models_base}/custom-model:countTokens"),
    ]


def test_config_and_apply_env_canonicalize_location_and_resource_region() -> None:
    assert resolve_model_location("gemini-3.8-live", "US-CENTRAL1") == "us-central1"
    assert (
        resolve_model_location("gemini-3.8-live", "GLOBAL", resource_region=" EUROPE-WEST4 ")
        == "europe-west4"
    )
    assert resolve_model_location("custom-model", "  Global  ") == "global"

    cfg_upper = AdkLabConfig(location="GLOBAL")
    assert cfg_upper.location == "global"
    assert cfg_upper.resource_region == "us-central1"

    cfg_padded = AdkLabConfig(location=" us-central1 ", resource_region=" US-EAST1 ")
    assert cfg_padded.location == "us-central1"
    assert cfg_padded.resource_region == "us-east1"

    for raw_loc, expected_loc in (
        ("GLOBAL", "global"),
        ("Global", "global"),
        (" us-central1 ", "us-central1"),
        ("US-CENTRAL1", "us-central1"),
        ("   ", "us-central1"),
        ("<your-gcp-location>", "us-central1"),
    ):
        env_map = {"GOOGLE_CLOUD_LOCATION": raw_loc}
        cfg = AdkLabConfig.from_env(environ={"GOOGLE_CLOUD_PROJECT": "acme-live-demo-01", **env_map})
        applied = cfg.apply_warning_free_env(env_map)
        assert env_map["GOOGLE_CLOUD_LOCATION"] == expected_loc
        assert applied["GOOGLE_CLOUD_LOCATION"] == expected_loc

    for placeholder_bucket in (
        "my-project-id-adk-basics",
        "my-project-id-adk-intermediate",
        "my-project-id-adk-advanced",
        "my-project-id-adk-agentcli",
    ):
        assert is_placeholder_project(placeholder_bucket) is True


def test_preflight_sanitizes_straddling_500_bodies_and_malformed_200_json(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace

    import google.auth
    import google.auth.transport.requests as req_mod

    opaque_sec = "opaque_straddle_secret_987654321"
    oauth_sec = "ya" + "29.StraddleSecretToken987654"
    rotated_sec = "opaque_rotated_json_err_secret_456"

    class _StraddleResp:
        def __init__(self, status_code: int, text: str = "", json_behavior: str = "ok") -> None:
            self.status_code = status_code
            self.text = text
            self._json_behavior = json_behavior

        def json(self) -> Any:
            if self._json_behavior == "value_error":
                raise ValueError(f"Expecting value: {rotated_sec} in live-secret-proj-42")
            if self._json_behavior == "list":
                return ["not-an-object"]
            return {"state": "ENABLED"}

    class _NoJsonResp:
        status_code = 200
        text = "<html>proxy error</html>"

    class _ScenarioSession:
        mode: str = "api_opaque"

        def __init__(self, creds: Any) -> None:
            self.credentials = creds

        def get(self, _url: str, **_kwargs: Any) -> Any:
            if self.mode == "api_opaque":
                self.credentials.token = opaque_sec
                return _StraddleResp(500, text=("X" * 185) + opaque_sec)
            if self.mode == "api_oauth":
                return _StraddleResp(500, text=("X" * 185) + oauth_sec)
            if self.mode == "json_value_error":
                self.credentials.token = rotated_sec
                return _StraddleResp(200, text="not-json", json_behavior="value_error")
            if self.mode == "json_list":
                return _StraddleResp(200, text='["not-an-object"]', json_behavior="list")
            if self.mode == "json_attr_error":
                return _NoJsonResp()
            return _StraddleResp(200)

        def post(self, _url: str, **_kwargs: Any) -> _StraddleResp:
            self.credentials.token = opaque_sec
            return _StraddleResp(500, text=("Y" * 185) + opaque_sec)

    monkeypatch.setattr(req_mod, "AuthorizedSession", _ScenarioSession)
    env = {"GOOGLE_CLOUD_PROJECT": "live-secret-proj-42", "GOOGLE_CLOUD_LOCATION": "us-central1"}

    # 1. Straddle-200 HTTP 500 in _probe_required_apis (opaque + oauth)
    for mode, secret, fragment in (
        ("api_opaque", opaque_sec, opaque_sec[:12]),
        ("api_oauth", oauth_sec, "StraddleSecret"),
    ):
        creds = SimpleNamespace(token=None)
        monkeypatch.setattr(
            google.auth,
            "default",
            lambda scopes=None, c=creds: (c, "live-secret-proj-42"),
        )
        _ScenarioSession.mode = mode
        with pytest.raises(AdkPreflightError) as exc_info:
            verify_gcp_preflight(
                required_apis=("aiplatform.googleapis.com",),
                check_live_apis=True,
                check_models=(),
                environ=env,
            )
        assert exc_info.value.exit_code == 2
        msg = str(exc_info.value)
        assert secret not in msg
        assert fragment not in msg

    # 2. Straddle-200 HTTP 500 in _probe_models
    creds_m = SimpleNamespace(token=None)
    monkeypatch.setattr(google.auth, "default", lambda scopes=None: (creds_m, "live-secret-proj-42"))
    with pytest.raises(AdkPreflightError) as exc_model:
        verify_gcp_preflight(
            required_apis=(),
            check_live_apis=False,
            check_models=("gemini-3.8-flash",),
            environ=env,
        )
    assert exc_model.value.exit_code == 2
    assert opaque_sec not in str(exc_model.value)
    assert opaque_sec[:12] not in str(exc_model.value)

    # 3. Malformed HTTP 200 in _probe_required_apis: ValueError with rotated token, non-dict JSON, missing .json
    for mode in ("json_value_error", "json_list", "json_attr_error"):
        creds_j = SimpleNamespace(token="pre_rotation_token_123")
        monkeypatch.setattr(
            google.auth,
            "default",
            lambda scopes=None, c=creds_j: (c, "live-secret-proj-42"),
        )
        _ScenarioSession.mode = mode
        with pytest.raises(AdkPreflightError) as exc_json:
            verify_gcp_preflight(
                required_apis=("aiplatform.googleapis.com",),
                check_live_apis=True,
                check_models=(),
                environ=env,
            )
        assert exc_json.value.exit_code == 2
        msg = str(exc_json.value)
        assert "invalid JSON" in msg
        assert rotated_sec not in msg
        assert "live-secret-proj-42" not in msg
        if mode == "json_value_error":
            assert "[REDACTED_SECRET]" in msg


def test_sanitizer_parity_embedded_contexts_and_redos_100kb() -> None:
    """GAP-C1-R5-02: all 5 runtime redaction regexes preserve parity across contexts and run <0.5s at 100KB."""
    gsa = "svc-acct+1@acme-live-demo-01.iam.gserviceaccount.com"
    gsa_safe = "svc-acct@my-project-id.iam.gserviceaccount.com"
    corp_email = "alice.bob+1@" + "g" + "oogle.com"
    googler_email = "bob-1@" + "g" + "ooglers.com"
    cloudtop_host = "devbox-01-dev-env.c." + "g" + "ooglers.com"
    corp_host = "docs.internal." + "c" + "orp." + "g" + "oogle.com"
    goog_host = "pypi-mirror.pkg." + "g" + "oog"
    goog_double_dot = "a..pypi-mirror.pkg." + "g" + "oog"

    sample = (
        f"standalone: {gsa} {corp_email} {googler_email} {cloudtop_host} {corp_host} {goog_host}\n"
        f'embedded: url="https://{cloudtop_host}/api" ref=({corp_host}/v1) '
        f"mirror=https://{goog_host}/simple edge={goog_double_dot} "
        f'json={{"sa":"{gsa}","email":"{corp_email}"}} safe={gsa_safe} '
        f"nonhost=..{'g'}oog ..{'c'}orp"
    )
    cleaned = sanitize_text(sample)
    for leaked in (gsa, corp_email, googler_email, cloudtop_host, corp_host, goog_host):
        assert leaked not in cleaned, (leaked, cleaned)
    assert "pypi-mirror.pkg." + "g" + "oog" not in cleaned
    assert gsa_safe in cleaned
    assert "sa@my-project-id.iam.gserviceaccount.com" in cleaned
    assert "workstation.example.invalid" in cleaned
    assert "internal.example.invalid" in cleaned
    assert "[REDACTED_EMAIL]" in cleaned
    assert ".." + "g" + "oog" in cleaned
    assert ".." + "c" + "orp" in cleaned

    nested = sanitize_dict({"host": f"https://{corp_host}/x", "emails": [corp_email, gsa]})
    assert nested["host"] == "https://internal.example.invalid/x"
    assert nested["emails"] == ["[REDACTED_EMAIL]", "sa@my-project-id.iam.gserviceaccount.com"]

    nested_with_pid = sanitize_dict(
        {"proj": "acme-live-demo-01", "sa": gsa},
        project_id="acme-live-demo-01",
    )
    assert nested_with_pid["proj"] == "my-project-id"
    assert "acme-live-demo-01" not in nested_with_pid["sa"]

    for label, payload in (
        ("100k_dots", "a." * 50_000),
        ("100k_dashes", "a-" * 50_000),
        ("100k_email_chars", "a.b_c+d-" * 12_500),
        ("100k_at_dots", "a@" + "b." * 50_000),
    ):
        t0 = time.perf_counter()
        assert sanitize_text(payload) == payload
        dt = time.perf_counter() - t0
        assert dt < 0.5, f"GAP-C1-R5-02 ReDoS on {label}: {dt:.4f}s >= 0.5s"


