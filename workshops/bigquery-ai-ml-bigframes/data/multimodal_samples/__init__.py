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
"""Pure-Python multi-industry multimodal fixture generator for the BigQuery AI workshop."""

from __future__ import annotations

from .generate_samples import (
    DEFAULT_OUTPUT_DIR,
    SAMPLE_CATALOG,
    generate_all_samples,
)

__all__ = [
    "DEFAULT_OUTPUT_DIR",
    "SAMPLE_CATALOG",
    "generate_all_samples",
]
