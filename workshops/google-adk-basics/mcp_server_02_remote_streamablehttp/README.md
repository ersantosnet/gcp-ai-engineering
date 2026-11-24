# Moved and Consolidated: `mcp_server_02_remote_streamablehttp`

This lesson has been consolidated into the modular ADK 2.15 curriculum layout alongside the deprecated SSE comparison:

- **New Location:** [Lesson `l05_2`: Remote MCP on Cloud Run (Streamable HTTP)](../m05_model_context_protocol/l05_2_remote_mcp_on_cloud_run/README.md)
- **Module Overview:** [Module 05 — Model Context Protocol (MCP)](../m05_model_context_protocol/README.md)

The updated lesson resolves the `:8000` port clash with `adk web` (binding local MCP to `127.0.0.1:8081/mcp`), removes external weather dependencies, and adds Cloud Run OIDC ID-token authentication via `header_provider`.

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
