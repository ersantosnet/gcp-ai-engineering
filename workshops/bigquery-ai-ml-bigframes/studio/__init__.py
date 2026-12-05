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
"""Interactive 5-tab BigQuery AI Showcase Studio bound to 127.0.0.1:8091."""

from __future__ import annotations

from .app import STUDIO_HOST, STUDIO_PORT, app, create_app
from .data_provider import StudioDataProvider, validate_allowed_gcs_uri

__all__ = [
    "STUDIO_HOST",
    "STUDIO_PORT",
    "StudioDataProvider",
    "app",
    "create_app",
    "validate_allowed_gcs_uri",
]
