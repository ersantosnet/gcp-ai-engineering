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
"""Lesson 07.1 exercise: Audit federated auth, dual-AlloyDB posture, Org Policy, and regions."""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from kc_ai_lab.catalog_ops import validate_regional_alignment  # noqa: E402, F401

ALLOWED_ORG_POLICY_SOURCES: frozenset[str] = frozenset(
    {"bigquery_mcp", "spanner", "cloudsql", "alloydb", "custom_mcp"}
)


def audit_connector_auth(connector_spec: Mapping[str, Any]) -> dict[str, Any]:
    """Audit a Gemini Enterprise connector spec against auth protocol and dual-AlloyDB rules.

    Requirements:
    - If `source == 'knowledge_catalog'` and `kind == 'data_store'`, raise `ValueError`
      (Knowledge Catalog is an app-level Assistant toggle, not a separate data store).
    - 1P Data Cloud MCP requires `auth_protocol` in `{'IAM', 'OAuth 2.1'}`.
    - 3P connectors and A2A require `auth_protocol == 'OAuth 2.0'`.
    - For AlloyDB with `auth_mode == 'AUTH_MODE_SERVICE_ACCOUNT'`, mark `high_risk=True`
      unless `allow_shared_sa_exception` is True.
    """
    raise NotImplementedError("TODO(07.1): Implement federated connector auth audit.")


def build_allowed_datasources_org_policy(
    project_id: str,
    allowed_sources: Sequence[str],
) -> dict[str, Any]:
    """Emit the Org Policy dict for `constraints/discoveryengine.managed.allowedDataSources`."""
    raise NotImplementedError("TODO(07.1): Build validated allowedDataSources Org Policy spec.")


def check_deployment_topology(app_location: str, gateway_region: str) -> dict[str, Any]:
    """Wrap `validate_regional_alignment` into `{aligned, app_location, gateway_region, error}`."""
    raise NotImplementedError("TODO(07.1): Verify Gemini Enterprise & Agent Gateway regional alignment.")
