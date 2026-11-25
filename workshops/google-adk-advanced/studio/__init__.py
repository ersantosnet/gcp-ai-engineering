# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Governance Studio web console mounting the Stage 3 Capstone ADK App on 127.0.0.1:8086."""

from .app import STUDIO_HOST, STUDIO_PORT, app, create_app

__all__ = ["STUDIO_HOST", "STUDIO_PORT", "app", "create_app"]
