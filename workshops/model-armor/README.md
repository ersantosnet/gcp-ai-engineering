# 🛡️ Google Cloud Model Armor Mastery Workshop (`workshops/model-armor/`)

A hands-on, beginner-friendly **6-Module, 24-Lesson** curriculum + **Interactive Red-Team vs. Blue-Team Web Arena (`127.0.0.1:8088`)** teaching **Google Cloud Model Armor** from first `sanitizeUserPrompt` call to enterprise governance across **Vertex AI Gemini, Google ADK (`ModelArmorPlugin`), LangChain, Gemini Enterprise (Agentspace), Agent Gateway, Google Cloud MCP Servers, Apigee, and GKE Inference Gateway**.

---

## 🏗️ End-to-End Architecture

```mermaid
flowchart LR
    U["👤 User / Attacker"] --> APP["AI App / Agent<br/>(Vertex AI, Google ADK, LangChain)"]
    APP -->|"sanitizeUserPrompt"| MA{"🛡️ Model Armor Regional Endpoint<br/>(modelarmor.us-central1.rep.googleapis.com)"}
    MA -->|"NO_MATCH_FOUND / SDP Redacted"| LLM["🤖 Gemini 3.8 Flash / GKE vLLM"]
    MA -->|"MATCH_FOUND + INSPECT_AND_BLOCK"| BLK["🚫 Blocked at Perimeter"]
    LLM -->|"sanitizeModelResponse"| MA2{"🛡️ Model Armor Response Guard"}
    MA2 -->|"Clean / Redacted"| U
    TOOL["🔧 MCP / RAG / Docs / Images"] -->|"after_tool_callback + ByteDataItem"| MA
    FS["🏢 Global Floor Settings<br/>(modelarmor.googleapis.com)"] -.->|"Org / Folder / Project Minimum"| MA
```

---

## 🚀 Quickstart

```bash
cd workshops/model-armor

# 1. Verify environment & provision the 4 workshop templates (add MODEL_ARMOR_CI_MOCK=1 for offline CI mode)
.venv/bin/python 00_setup/setup_project.py
.venv/bin/python 00_setup/create_workshop_templates.py
.venv/bin/python 00_setup/verify_environment.py

# 2. Run all 24 lesson demos, solutions, and the 100-point Capstone CTF grader
MODEL_ARMOR_CI_MOCK=1 .venv/bin/python scripts/run_all_live.py

# 3. Launch the Interactive Model Armor Live Arena Web UI on http://localhost:8088
MODEL_ARMOR_CI_MOCK=1 .venv/bin/python arena/app.py
```

---

## 📚 Curriculum Map (`00_setup` + 6 Modules × 4 Lessons = 24 Hands-On Lessons)

| Module | Lessons | Primary Focus |
| :--- | :--- | :--- |
| [`00_setup/`](./00_setup/00_setup_model_armor_environment.ipynb) | Setup & Smoke Test | APIs, IAM (`roles/modelarmor.{admin,user,viewer}`), Regional REP endpoint, 4 `ma-ws-*` templates |
| [`01_foundations_and_templates/`](./01_foundations_and_templates/README.md) | `01.1` – `01.4` | Threat landscape, Regional vs Global `403`, Template CRUD, `SanitizationResult`, Guarded Gemini Chat |
| [`02_core_safety_and_sdp_filters/`](./02_core_safety_and_sdp_filters/README.md) | `02.1` – `02.4` | Direct/Indirect/Multilingual PI (`< 3 words` rule), 4 RAI categories + CSAM, SDP Basic vs Advanced (`deidentify_result.data.text`), Malicious URIs (`256-URL cap`), PDF/Office (`69B–4MB`), Images (`us`/`eu`), In-Memory 70B EICAR |
| [`03_governance_floor_settings_and_exclusions/`](./03_governance_floor_settings_and_exclusions/README.md) | `03.1` – `03.4` | Hierarchical `FloorSetting` (`Org` → `Folder` → `Project`), `WordList`/`RegexRule` exclusions, `STABLE`/`LATEST` filter versions, `BUFFERED` vs `REALTIME` streaming, Quotas & FinOps (`2M free + $0.10/1M`) |
| [`04_framework_integrations_vertex_adk_langchain/`](./04_framework_integrations_vertex_adk_langchain/README.md) | `04.1` – `04.4` | Vertex AI `ModelArmorConfig`, Google ADK `ModelArmorPlugin`, LangChain Runnables & Middleware, closing the 3 ADK plugin gaps (`after_tool_callback`, SDP rewrite, `ByteDataItem`) |
| [`05_platform_and_edge_integrations/`](./05_platform_and_edge_integrations/README.md) | `05.1` – `05.4` | Gemini Enterprise / Agentspace, Agent Gateway & Cloud Networking, Google Cloud MCP (`McpServerFloorSetting`), Apigee & GKE Inference Gateway (`ext_proc`) |
| [`06_observability_governance_and_capstone/`](./06_observability_governance_and_capstone/README.md) | `06.1` – `06.4` | Cloud Logging & Audit Logs, Cloud Monitoring & Troubleshooting Playbook, Data Residency & Compliance, and **Capstone Red-Team vs. Blue-Team CTF (`grade.py`)** |

---

## 🧭 Instructor Kit & Reference Hubs

- **Instructor Guide:** [`INSTRUCTOR_GUIDE.md`](./INSTRUCTOR_GUIDE.md)
- **Reference Architectures:** [`architectures/README.md`](./architectures/README.md)
- **One-Page Cheatsheets & Matrices:** [`cheatsheets/README.md`](./cheatsheets/README.md)
- **Module Lecture Notes:** [`lectures/`](./lectures/)
- **Marp Slide Decks:** [`slides/`](./slides/)
- **Interactive Web Arena (`127.0.0.1:8088`):** [`arena/app.py`](./arena/app.py)

---

## Official Model Armor Documentation References (All 64 Official Pages)

| # | Documentation Page | Official URL |
| :---: | :--- | :--- |
| 1 | Model Armor — `access-control/access-control-iam` | [https://docs.cloud.google.com/model-armor/access-control/access-control-iam](https://docs.cloud.google.com/model-armor/access-control/access-control-iam) |
| 2 | Model Armor — `access-control/roles-permissions` | [https://docs.cloud.google.com/model-armor/access-control/roles-permissions](https://docs.cloud.google.com/model-armor/access-control/roles-permissions) |
| 3 | Model Armor — `access-control/service-accounts` | [https://docs.cloud.google.com/model-armor/access-control/service-accounts](https://docs.cloud.google.com/model-armor/access-control/service-accounts) |
| 4 | Model Armor — `audit-logging-model-armor` | [https://docs.cloud.google.com/model-armor/audit-logging-model-armor](https://docs.cloud.google.com/model-armor/audit-logging-model-armor) |
| 5 | Model Armor — `best-practices` | [https://docs.cloud.google.com/model-armor/best-practices](https://docs.cloud.google.com/model-armor/best-practices) |
| 6 | Model Armor — `billing-questions` | [https://docs.cloud.google.com/model-armor/billing-questions](https://docs.cloud.google.com/model-armor/billing-questions) |
| 7 | Model Armor — `compliance` | [https://docs.cloud.google.com/model-armor/compliance](https://docs.cloud.google.com/model-armor/compliance) |
| 8 | Model Armor — `configure-exclusion-rules` | [https://docs.cloud.google.com/model-armor/configure-exclusion-rules](https://docs.cloud.google.com/model-armor/configure-exclusion-rules) |
| 9 | Model Armor — `configure-floor-settings` | [https://docs.cloud.google.com/model-armor/configure-floor-settings](https://docs.cloud.google.com/model-armor/configure-floor-settings) |
| 10 | Model Armor — `configure-logging` | [https://docs.cloud.google.com/model-armor/configure-logging](https://docs.cloud.google.com/model-armor/configure-logging) |
| 11 | Model Armor — `data-residency` | [https://docs.cloud.google.com/model-armor/data-residency](https://docs.cloud.google.com/model-armor/data-residency) |
| 12 | Model Armor — `feature-availability-by-region` | [https://docs.cloud.google.com/model-armor/feature-availability-by-region](https://docs.cloud.google.com/model-armor/feature-availability-by-region) |
| 13 | Model Armor — `integrations` | [https://docs.cloud.google.com/model-armor/integrations](https://docs.cloud.google.com/model-armor/integrations) |
| 14 | Model Armor — `locations` | [https://docs.cloud.google.com/model-armor/locations](https://docs.cloud.google.com/model-armor/locations) |
| 15 | Model Armor — `manage-templates` | [https://docs.cloud.google.com/model-armor/manage-templates](https://docs.cloud.google.com/model-armor/manage-templates) |
| 16 | Model Armor — `model-armor-agent-gateway-integration` | [https://docs.cloud.google.com/model-armor/model-armor-agent-gateway-integration](https://docs.cloud.google.com/model-armor/model-armor-agent-gateway-integration) |
| 17 | Model Armor — `model-armor-agentspace-integration` | [https://docs.cloud.google.com/model-armor/model-armor-agentspace-integration](https://docs.cloud.google.com/model-armor/model-armor-agentspace-integration) |
| 18 | Model Armor — `model-armor-apigee-integration` | [https://docs.cloud.google.com/model-armor/model-armor-apigee-integration](https://docs.cloud.google.com/model-armor/model-armor-apigee-integration) |
| 19 | Model Armor — `model-armor-gemini-enterprise-integration` | [https://docs.cloud.google.com/model-armor/model-armor-gemini-enterprise-integration](https://docs.cloud.google.com/model-armor/model-armor-gemini-enterprise-integration) |
| 20 | Model Armor — `model-armor-gke-integration` | [https://docs.cloud.google.com/model-armor/model-armor-gke-integration](https://docs.cloud.google.com/model-armor/model-armor-gke-integration) |
| 21 | Model Armor — `model-armor-langchain-integration` | [https://docs.cloud.google.com/model-armor/model-armor-langchain-integration](https://docs.cloud.google.com/model-armor/model-armor-langchain-integration) |
| 22 | Model Armor — `model-armor-mcp-google-cloud-integration` | [https://docs.cloud.google.com/model-armor/model-armor-mcp-google-cloud-integration](https://docs.cloud.google.com/model-armor/model-armor-mcp-google-cloud-integration) |
| 23 | Model Armor — `model-armor-networking-integration` | [https://docs.cloud.google.com/model-armor/model-armor-networking-integration](https://docs.cloud.google.com/model-armor/model-armor-networking-integration) |
| 24 | Model Armor — `model-armor-vertex-integration` | [https://docs.cloud.google.com/model-armor/model-armor-vertex-integration](https://docs.cloud.google.com/model-armor/model-armor-vertex-integration) |
| 25 | Model Armor — `monitoring-dashboard` | [https://docs.cloud.google.com/model-armor/monitoring-dashboard](https://docs.cloud.google.com/model-armor/monitoring-dashboard) |
| 26 | Model Armor — `overview` | [https://docs.cloud.google.com/model-armor/overview](https://docs.cloud.google.com/model-armor/overview) |
| 27 | Model Armor — `quotas` | [https://docs.cloud.google.com/model-armor/quotas](https://docs.cloud.google.com/model-armor/quotas) |
| 28 | Model Armor — `reference/libraries` | [https://docs.cloud.google.com/model-armor/reference/libraries](https://docs.cloud.google.com/model-armor/reference/libraries) |
| 29 | Model Armor — `reference/rest` | [https://docs.cloud.google.com/model-armor/reference/rest](https://docs.cloud.google.com/model-armor/reference/rest) |
| 30 | Model Armor — `reference/rest/index` | [https://docs.cloud.google.com/model-armor/reference/rest/index](https://docs.cloud.google.com/model-armor/reference/rest/index) |
| 31 | Model Armor — `reference/rest/v1/Code` | [https://docs.cloud.google.com/model-armor/reference/rest/v1/Code](https://docs.cloud.google.com/model-armor/reference/rest/v1/Code) |
| 32 | Model Armor — `reference/rest/v1/DataItem` | [https://docs.cloud.google.com/model-armor/reference/rest/v1/DataItem](https://docs.cloud.google.com/model-armor/reference/rest/v1/DataItem) |
| 33 | Model Armor — `reference/rest/v1/FloorSetting` | [https://docs.cloud.google.com/model-armor/reference/rest/v1/FloorSetting](https://docs.cloud.google.com/model-armor/reference/rest/v1/FloorSetting) |
| 34 | Model Armor — `reference/rest/v1/MultiLanguageDetectionMetadata` | [https://docs.cloud.google.com/model-armor/reference/rest/v1/MultiLanguageDetectionMetadata](https://docs.cloud.google.com/model-armor/reference/rest/v1/MultiLanguageDetectionMetadata) |
| 35 | Model Armor — `reference/rest/v1/OperationMetadata` | [https://docs.cloud.google.com/model-armor/reference/rest/v1/OperationMetadata](https://docs.cloud.google.com/model-armor/reference/rest/v1/OperationMetadata) |
| 36 | Model Armor — `reference/rest/v1/SanitizationResult` | [https://docs.cloud.google.com/model-armor/reference/rest/v1/SanitizationResult](https://docs.cloud.google.com/model-armor/reference/rest/v1/SanitizationResult) |
| 37 | Model Armor — `reference/rest/v1/StreamingMode` | [https://docs.cloud.google.com/model-armor/reference/rest/v1/StreamingMode](https://docs.cloud.google.com/model-armor/reference/rest/v1/StreamingMode) |
| 38 | Model Armor — `reference/rest/v1/folders.locations` | [https://docs.cloud.google.com/model-armor/reference/rest/v1/folders.locations](https://docs.cloud.google.com/model-armor/reference/rest/v1/folders.locations) |
| 39 | Model Armor — `reference/rest/v1/folders.locations/getFloorSetting` | [https://docs.cloud.google.com/model-armor/reference/rest/v1/folders.locations/getFloorSetting](https://docs.cloud.google.com/model-armor/reference/rest/v1/folders.locations/getFloorSetting) |
| 40 | Model Armor — `reference/rest/v1/folders.locations/updateFloorSetting` | [https://docs.cloud.google.com/model-armor/reference/rest/v1/folders.locations/updateFloorSetting](https://docs.cloud.google.com/model-armor/reference/rest/v1/folders.locations/updateFloorSetting) |
| 41 | Model Armor — `reference/rest/v1/organizations.locations` | [https://docs.cloud.google.com/model-armor/reference/rest/v1/organizations.locations](https://docs.cloud.google.com/model-armor/reference/rest/v1/organizations.locations) |
| 42 | Model Armor — `reference/rest/v1/organizations.locations/getFloorSetting` | [https://docs.cloud.google.com/model-armor/reference/rest/v1/organizations.locations/getFloorSetting](https://docs.cloud.google.com/model-armor/reference/rest/v1/organizations.locations/getFloorSetting) |
| 43 | Model Armor — `reference/rest/v1/organizations.locations/updateFloorSetting` | [https://docs.cloud.google.com/model-armor/reference/rest/v1/organizations.locations/updateFloorSetting](https://docs.cloud.google.com/model-armor/reference/rest/v1/organizations.locations/updateFloorSetting) |
| 44 | Model Armor — `reference/rest/v1/projects.locations` | [https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations](https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations) |
| 45 | Model Armor — `reference/rest/v1/projects.locations.templates` | [https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates](https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates) |
| 46 | Model Armor — `reference/rest/v1/projects.locations.templates/create` | [https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates/create](https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates/create) |
| 47 | Model Armor — `reference/rest/v1/projects.locations.templates/delete` | [https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates/delete](https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates/delete) |
| 48 | Model Armor — `reference/rest/v1/projects.locations.templates/get` | [https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates/get](https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates/get) |
| 49 | Model Armor — `reference/rest/v1/projects.locations.templates/list` | [https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates/list](https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates/list) |
| 50 | Model Armor — `reference/rest/v1/projects.locations.templates/patch` | [https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates/patch](https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates/patch) |
| 51 | Model Armor — `reference/rest/v1/projects.locations.templates/sanitizeModelResponse` | [https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates/sanitizeModelResponse](https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates/sanitizeModelResponse) |
| 52 | Model Armor — `reference/rest/v1/projects.locations.templates/sanitizeUserPrompt` | [https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates/sanitizeUserPrompt](https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations.templates/sanitizeUserPrompt) |
| 53 | Model Armor — `reference/rest/v1/projects.locations/get` | [https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations/get](https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations/get) |
| 54 | Model Armor — `reference/rest/v1/projects.locations/getFloorSetting` | [https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations/getFloorSetting](https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations/getFloorSetting) |
| 55 | Model Armor — `reference/rest/v1/projects.locations/list` | [https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations/list](https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations/list) |
| 56 | Model Armor — `reference/rest/v1/projects.locations/updateFloorSetting` | [https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations/updateFloorSetting](https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations/updateFloorSetting) |
| 57 | Model Armor — `release-notes` | [https://docs.cloud.google.com/model-armor/release-notes](https://docs.cloud.google.com/model-armor/release-notes) |
| 58 | Model Armor — `resources` | [https://docs.cloud.google.com/model-armor/resources](https://docs.cloud.google.com/model-armor/resources) |
| 59 | Model Armor — `retry-strategy` | [https://docs.cloud.google.com/model-armor/retry-strategy](https://docs.cloud.google.com/model-armor/retry-strategy) |
| 60 | Model Armor — `sanitize-prompts-responses` | [https://docs.cloud.google.com/model-armor/sanitize-prompts-responses](https://docs.cloud.google.com/model-armor/sanitize-prompts-responses) |
| 61 | Model Armor — `set-filter-version` | [https://docs.cloud.google.com/model-armor/set-filter-version](https://docs.cloud.google.com/model-armor/set-filter-version) |
| 62 | Model Armor — `support` | [https://docs.cloud.google.com/model-armor/support](https://docs.cloud.google.com/model-armor/support) |
| 63 | Model Armor — `troubleshooting` | [https://docs.cloud.google.com/model-armor/troubleshooting](https://docs.cloud.google.com/model-armor/troubleshooting) |
| 64 | Model Armor — `version-history` | [https://docs.cloud.google.com/model-armor/version-history](https://docs.cloud.google.com/model-armor/version-history) |
