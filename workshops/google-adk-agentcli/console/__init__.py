# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Production Ops Console for workshops/google-adk-agentcli/ (127.0.0.1:8087)."""

from __future__ import annotations

from .app import DEFAULT_HOST, DEFAULT_PORT, app, create_app

__all__ = ["DEFAULT_HOST", "DEFAULT_PORT", "app", "create_app"]
