# 🏗️ Model Armor Reference Architectures (`architectures/`)

| Architecture Blueprint | Focus Area |
| :--- | :--- |
| [`01_regional_rep_vs_global_floorsetting.md`](./01_regional_rep_vs_global_floorsetting.md) | Regional REP Endpoint (`modelarmor.{location}.rep.googleapis.com`) vs. Global FloorSetting Endpoint (`modelarmor.googleapis.com`) |
| [`02_sdp_basic_vs_advanced_deidentify_pipeline.md`](./02_sdp_basic_vs_advanced_deidentify_pipeline.md) | Cloud DLP `InspectTemplate` + `DeidentifyTemplate` Pipeline & `deidentify_result.data.text` Forwarding |
| [`03_adk_plugin_and_after_tool_callback_guard.md`](./03_adk_plugin_and_after_tool_callback_guard.md) | Google ADK `ModelArmorPlugin` + Closing the 3 Gaps (`after_tool_callback`, SDP Rewrite, `ByteDataItem`) |
| [`04_gemini_enterprise_agent_gateway_mcp_topology.md`](./04_gemini_enterprise_agent_gateway_mcp_topology.md) | Gemini Enterprise (Agentspace), Agent Gateway, & Google Cloud MCP Server Protection |
| [`05_apigee_and_gke_inference_gateway_edge.md`](./05_apigee_and_gke_inference_gateway_edge.md) | Apigee API Proxy Shared Flows & GKE Inference Gateway (`ext_proc`) for Open-Weight Models |
