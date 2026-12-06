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
"""Unit tests for `kc_ai_lab` config, preflight, datasets, plots, ledger, teardown, and sanitizer."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from kc_ai_lab.config import (
    DEFAULT_BQ_DATASET,
    DEFAULT_STUDIO_PORT,
    MIN_BYTES_BILLED,
    KcAiConfig,
    is_placeholder_project,
    load_config,
    load_dotenv_file,
    mask_identifier,
)
from kc_ai_lab.datasets import (
    CERTIFIED_TABLES,
    RESTRICTED_TABLES,
    TRAP_TABLES,
    generate_knowledge_signals,
    load_glossary_seed,
)
from kc_ai_lab.ledger import active_resources, mark_resource_status, record_resource
from kc_ai_lab.plots import plot_ablation_lift, plot_context_compression, plot_dq_scorecard
from kc_ai_lab.preflight import (
    KcAiPreflightError,
    detect_runtime_environment,
    is_rapt_error,
    verify_gcp_preflight,
)
from kc_ai_lab.sanitizer import sanitize_notebook_file, sanitize_text
from kc_ai_lab.teardown import teardown_owner


def test_config_defaults_and_validation() -> None:
    cfg = KcAiConfig(project_id="acme-analytics-prod")
    assert cfg.is_valid_project
    assert cfg.bq_dataset == DEFAULT_BQ_DATASET == "kc_ai_workshop"
    assert cfg.studio_port == DEFAULT_STUDIO_PORT == 8092
    assert cfg.effective_bucket == "acme-analytics-prod-kc-ai-workshop"
    assert cfg.dlp_template_name.endswith("/deidentifyTemplates/kc-ai-workshop-dlp-deid")
    assert cfg.model_armor_template_name.endswith("/templates/kc-ai-workshop-ma-guard")

    with pytest.raises(ValueError):
        KcAiConfig(project_id="acme-analytics-prod", max_bytes_billed=MIN_BYTES_BILLED - 1)
    with pytest.raises(ValueError):
        KcAiConfig(project_id="acme-analytics-prod", studio_host="0.0.0.0")
    with pytest.raises(ValueError):
        KcAiConfig(project_id="acme-analytics-prod", dlp_template_id="bad_underscore")


def test_dotenv_skips_example_and_placeholders(tmp_path: Path) -> None:
    ex = tmp_path / ".env.example"
    ex.write_text("GOOGLE_CLOUD_PROJECT=should-never-load\n", encoding="utf-8")
    assert load_dotenv_file(env_path=ex) == {}

    real = tmp_path / ".env"
    real.write_text(
        "GOOGLE_CLOUD_PROJECT=your-gcp-project-id\nKC_AI_STUDIO_PORT=8092\n",
        encoding="utf-8",
    )
    loaded = load_dotenv_file(env_path=real)
    assert "GOOGLE_CLOUD_PROJECT" not in loaded
    assert loaded["KC_AI_STUDIO_PORT"] == "8092"
    cfg = load_config(environ={"GOOGLE_CLOUD_PROJECT": "acme-live-demo"}, env_path=real)
    assert cfg.project_id == "acme-live-demo"


def test_preflight_runtime_and_rapt_detection(tmp_path: Path) -> None:
    assert detect_runtime_environment({"COLAB_ENTERPRISE": "1"}) == "colab_enterprise"
    assert detect_runtime_environment({"BIGQUERY_STUDIO": "1"}) == "bq_studio"
    assert detect_runtime_environment({}) == "local"
    assert is_rapt_error("google.auth.exceptions.RefreshError: invalid_rapt")
    assert is_placeholder_project("<your-project-id>")
    assert mask_identifier("acme-analytics-prod") == "acm***od"

    with pytest.raises(KcAiPreflightError):
        verify_gcp_preflight(environ={"GOOGLE_CLOUD_PROJECT": ""}, env_path=tmp_path / ".env", check_live_apis=False)
    with pytest.raises(KcAiPreflightError):
        verify_gcp_preflight(environ={"GOOGLE_CLOUD_PROJECT": "BAD_UPPER"}, env_path=tmp_path / ".env", check_live_apis=False)


def test_datasets_and_headless_plots(tmp_path: Path) -> None:
    assert "retail_fct_orders_certified" in CERTIFIED_TABLES
    assert "tmp_retail_revenue_dump_v2" in TRAP_TABLES
    assert "thelook_users_copy" in RESTRICTED_TABLES
    glossary = load_glossary_seed()
    assert len(glossary["terms"]) >= 6

    written = generate_knowledge_signals(output_dir=tmp_path / "signals")
    assert len(written) == 4
    pdfs = [p for p in written if p.suffix == ".pdf"]
    assert len(pdfs) == 1 and pdfs[0].read_bytes().startswith(b"%PDF-1.4")

    p1 = tmp_path / "comp.png"
    p2 = tmp_path / "ablation.png"
    p3 = tmp_path / "dq.png"
    plot_context_compression(["Retail", "FinTech"], [1200, 1500], [320, 410], output_path=p1)
    plot_ablation_lift(["T0", "T1", "T2", "T3"], [0.4, 0.65, 0.85, 0.95], output_path=p2)
    plot_dq_scorecard(["COMPLETENESS", "FRESHNESS"], [1.0, 0.72], output_path=p3)
    assert all(p.is_file() and p.stat().st_size > 500 for p in (p1, p2, p3))


def test_ledger_teardown_and_sanitizer(tmp_path: Path) -> None:
    ledger_path = tmp_path / "state.json"
    cfg = KcAiConfig(project_id="acme-analytics-prod")
    record_resource("bq_table", "acme.kc_ai_workshop.t1", owner_tag="lesson_01", ledger_path=ledger_path)
    record_resource("data_agent", "projects/acme/locations/global/dataAgents/a1", owner_tag="lesson_01", ledger_path=ledger_path)
    record_resource("bq_table", "acme.kc_ai_workshop.keep", owner_tag="other_owner", ledger_path=ledger_path)

    deleted_order: list[str] = []
    report = teardown_owner(
        "lesson_01",
        cfg,
        dry_run=False,
        ledger_path=ledger_path,
        deleter=lambda kind, res_id, _cfg: deleted_order.append(kind),
    )
    assert deleted_order == ["data_agent", "bq_table"]
    assert report.remaining_active == 0
    assert len(active_resources(owner_tag="other_owner", ledger_path=ledger_path)) == 1
    assert not mark_resource_status(
        "bq_table", "acme.kc_ai_workshop.keep", "DELETED", expected_owner_tag="wrong", ledger_path=ledger_path
    )

    synth_tok = "ya29" + ".synthetic_token_123"
    cleaned = sanitize_text(f"proj=acme-secret tok={synth_tok}", project_id="acme-secret")
    assert "acme-secret" not in cleaned and synth_tok not in cleaned

    nb_file = tmp_path / "sample.ipynb"
    nb_file.write_text(
        json.dumps(
            {
                "nbformat": 4,
                "nbformat_minor": 5,
                "metadata": {},
                "cells": [
                    {
                        "cell_type": "code",
                        "source": ["print(1)"],
                        "outputs": [{"output_type": "stream", "text": [f"tok={synth_tok}\n"]}],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    assert sanitize_notebook_file(nb_file) == 1
    assert synth_tok not in nb_file.read_text(encoding="utf-8")
