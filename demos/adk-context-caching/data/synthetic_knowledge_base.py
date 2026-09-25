"""Deterministic ~4,500-token Synthetic Enterprise Runbook for Context Caching.

Gemini 2.5 models enforce a minimum cacheable prefix floor of 2,048 tokens
(and Gemini 3 models enforce 4,096 tokens). This generator constructs a rich,
structured 12-section Enterprise Cloud Architecture, Security, FinOps & SRE
Reference Manual (~4,600 tokens / ~18,500 characters) so that both Implicit
Caching and Explicit Caching deterministically cross the token threshold while
providing verifiable ground-truth answers to benchmark queries.
"""

from __future__ import annotations

from typing import TypedDict


class BenchmarkQuery(TypedDict):
    id: str
    title: str
    question: str
    expected_keyword: str
    target_section: str


SYSTEM_INSTRUCTION_PREFIX: str = """You are the Project Atlas Principal Cloud Architect & SRE Governance Assistant.
Your primary responsibility is to answer engineering, security, FinOps, and incident response questions strictly using the official "Project Atlas Enterprise Architecture, Security & SRE Reference Manual v4.2" provided below.

RESPONSE RULES:
1. Always cite the exact Section Number (e.g., [Section 4.2]) and Policy/Error Code (e.g., ATLAS-SEC-009 or ERR-KMS-409) from the reference manual.
2. Keep answers concise (2 to 4 sentences max) and include the exact numerical thresholds (RTO, RPO, token quotas, or TTLs) specified in the manual.
3. Never invent policies outside the provided reference manual.
"""


def _build_enterprise_manual_sections() -> str:
    """Builds a deterministic ~4,600-token (18,500+ char) reference document."""
    base_sections = [
        (
            "SECTION 1: MULTI-REGION TOPOLOGY & DISASTER RECOVERY TIERS (ATLAS-ARCH-001)",
            """
1.1 Primary & Failover Regions:
- Tier-0 Mission-Critical Workloads (Payment Ledger, Identity Token Service, Real-Time Fraud Scoring Engine) MUST deploy active-active across `us-central1` (Iowa, Primary) and `us-east4` (Northern Virginia, Secondary), with asynchronous witness replication in `europe-west1` (Belgium).
- Recovery Time Objective (RTO) for Tier-0 services is strictly 45 seconds (`RTO=45s`), and Recovery Point Objective (RPO) is zero data loss (`RPO=0s`) for Spanner multi-region (`nam11`) transactions and 5 seconds (`RPO=5s`) for BigQuery cross-region dataset replication.
- Tier-1 Business-Operational Workloads (Customer Analytics Hub, Merchant Reporting API, Batch Feature Store) operate in `us-central1` with warm standby in `us-west1` (Oregon), enforcing `RTO=15m` (900 seconds) and `RPO=5m` (300 seconds).
- Tier-2 Internal Productivity & Sandbox Workloads run single-region in `us-central1` with daily GCS Archive snapshots (`RTO=4h`, `RPO=24h`).

1.2 Global Load Balancing & Cloud Armor Edge Defense:
- Every external HTTPS endpoint must terminate on Global External Application Load Balancer (`GXLB-ATLAS-PROD-01`) backed by Cloud Armor Enterprise Policy `CA-POL-ZERO-TRUST-2026`.
- Adaptive Protection auto-mitigates L7 volumetric spikes exceeding 12,500 requests/second per client `/24` subnet with HTTP status `429 Too Many Requests` and custom header `X-Atlas-Throttle-Reason: CA-RATE-LIMIT-12500`.
- Mutual TLS (mTLS) with Private CA pool `projects/atlas-security-prod/locations/us-central1/caPools/atlas-mesh-ca-v4` is mandatory for all east-west microservice RPC calls.
""",
        ),
        (
            "SECTION 2: CRYPTOGRAPHY, CMEK ROTATION & ZERO-DATA-RETENTION (ATLAS-SEC-002)",
            """
2.1 Customer-Managed Encryption Keys (CMEK) & Cloud HSM:
- All persistent storage across BigQuery, Cloud Spanner, AlloyDB, Vertex AI Reasoning Engines, and Explicit Context Caches (`CachedContent`) MUST be encrypted using Cloud HSM keys (`PROTECTION_LEVEL=HSM`) hosted in project `atlas-kms-vault-prod`.
- Cryptographic rotation period for primary symmetric keys (`KMS-KEY-ATLAS-DATA-V4`) is strictly 30 days (`2,592,000 seconds`), with emergency break-glass rotation (`ERR-KMS-409-COMPROMISE`) completing within 180 seconds across all regional key rings.
- Service accounts attempting to create unencrypted Vertex AI resources or GCS buckets without `default_kms_key_name` are blocked at admission by Organization Policy constraint `constraints/gcp.restrictNonCmekServices`.

2.2 Zero Data Retention (ZDR) & In-Memory Context Caching Governance:
- Under Policy `ATLAS-SEC-ZDR-009`, Gemini 2.5 Pro, Gemini 2.5 Flash, and Gemini 2.5 Flash-Lite inference endpoints operate with project-level Zero Data Retention verified via `GET /v1/projects/atlas-ai-prod/cacheConfig`.
- Implicit Context Caching stores repeated prompt prefixes strictly in volatile RAM (never written to persistent disk at rest), isolated per GCP project number, with an automatic in-memory eviction ceiling of 24 hours (`86,400s`).
- Explicit Context Caching (`projects/<project>/locations/<location>/cachedContents/<cache_id>`) defaults to a 60-minute Time-To-Live (`TTL=3600s` / `60m`), supports programmatic TTL updates up to 72 hours (`259,200s`) for approved production agents, and MUST be explicitly deleted (`client.caches.delete`) during graceful container shutdown (`SIGTERM`) to prevent orphaned token-hour storage charges.
""",
        ),
        (
            "SECTION 3: IDENTITY, SERVICE ACCOUNT IMPERSONATION & SUB-AGENT IAM (ATLAS-IAM-003)",
            """
3.1 Three-Tier Agent Identity Hierarchy:
- Tier-0 Root Router Agent (`sa-atlas-root-router@atlas-ai-prod.iam.gserviceaccount.com`): Zero direct database or bucket read/write permissions (`roles/aiplatform.user` only). Responsible solely for intent classification, semantic routing, and A2A task delegation.
- Tier-1 Read-Only Analyst Sub-Agent (`sa-atlas-analyst-ro@atlas-ai-prod.iam.gserviceaccount.com`): Granted `roles/bigquery.dataViewer` and `roles/bigquery.jobUser` scoped exclusively to dataset `atlas_curated_analytics` with row-level security filter `region_access = SESSION_USER()`.
- Tier-2 Privileged Remediation Sub-Agent (`sa-atlas-sre-remediator@atlas-ai-prod.iam.gserviceaccount.com`): Granted `roles/cloudsql.client` and `roles/spanner.databaseUser` only via short-lived OAuth2 impersonated access tokens (`lifetime=600s` / 10 minutes) requiring cryptographic Human-in-the-Loop (HITL) approval payload `HITL-SIG-ECDSA-P256`.

3.2 Token Exchange & Principal Propagation Rules:
- Impersonation chains exceeding depth `2` (`hop_count > 2`) are rejected with error code `ERR-IAM-HOP-LIMIT-802`.
- Every ADK `before_tool_callback` must validate that `tool_context.state["iam_tier"]` matches the minimum required privilege level of the target tool before invoking downstream RPCs.
""",
        ),
        (
            "SECTION 4: AI FINOPS, MODEL ROUTING & CONTEXT CACHING ECONOMICS (ATLAS-FINOPS-004)",
            """
4.1 Gemini 2.5 Tiered Token Pricing & Routing Matrix:
- `gemini-2.5-flash-lite`: Standard Input `$0.075 / 1M tokens`, Cached Input `$0.0075 / 1M tokens` (90% discount). Assigned to high-volume classification, PII redaction, and entity extraction (`latency SLA < 250ms`).
- `gemini-2.5-flash`: Standard Input `$0.150 / 1M tokens`, Cached Input `$0.015 / 1M tokens` (90% discount), Explicit Cache Storage `$1.00 / 1M tokens / hour`. Assigned to multi-turn enterprise RAG, runbook Q&A, and tool orchestration (`latency SLA < 850ms`).
- `gemini-2.5-pro`: Standard Input `$1.250 / 1M tokens` (`<= 200K` context), Cached Input `$0.125 / 1M tokens` (90% discount), Explicit Cache Storage `$4.50 / 1M tokens / hour`. Assigned to formal verification, complex root-cause analysis, and multi-file code synthesis (`latency SLA < 3,500ms`).

4.2 Break-Even Math for Explicit vs. Implicit Caching (Policy `ATLAS-FIN-CACHE-104`):
- Because Gemini 2.5 Cached Input tokens receive a **90% discount** (`$0.015 / 1M` vs. `$0.150 / 1M` on Flash, saving `$0.135 / 1M tokens` per query) while Explicit Cache storage costs `$1.00 / 1M tokens / hour`:
  - A 60-minute (`1.0 hour`) explicit cache breaks even at exactly `($1.00 / $0.135) = 7.41` requests/hour (**8 requests per hour**).
  - Any shared system prompt or reference document queried **8 or more times per hour** across user sessions achieves guaranteed net financial savings with Explicit Caching (`TTL=3600s`).
  - For bursty single-user sessions with fewer than 8 queries/hour, place the static reference document at index `0` of the prompt to capture **Implicit Caching** (`90%` token discount with `$0.00` hourly storage fee) or configure ADK `ContextCacheConfig(ttl_seconds=1800, min_tokens=2048, cache_intervals=10)`.
""",
        ),
        (
            "SECTION 5: BIGQUERY AI, VECTOR SEARCH & PROPERTY GRAPH STANDARDS (ATLAS-DATA-005)",
            """
5.1 BigQuery Vector Index & Embedding Governance:
- All text embeddings in BigQuery (`atlas_curated_analytics.doc_embeddings`) MUST use `gemini-embedding-001` (`output_dimensionality=3072`, `task_type='RETRIEVAL_DOCUMENT'` for corpus indexing and `task_type='RETRIEVAL_QUERY'` for live search).
- Tables exceeding 5,000,000 rows must maintain a `TREE_AH` vector index (`distance_type='COSINE'`, `num_lists=2000`, `fraction_lists_to_search=0.05`) refreshed automatically whenever unindexed delta rows exceed 10%.
- Partitioning on `ingestion_date` (`DATE`) and clustering on `tenant_id, document_category` are mandatory; unpartitioned full-table scans on tables larger than `50 GiB` fail pre-execution validation (`ERR-BQ-SCAN-LIMIT-50G`).

5.2 ISO GQL & BigQuery Property Graph (`CREATE PROPERTY GRAPH`):
- Financial fraud ring traversal queries run on property graph `atlas_curated_analytics.payment_entity_graph` joining vertex tables `Accounts`, `Merchants`, and `Devices` via edge tables `WireTransfers` and `SharedDeviceLogins`.
- Maximum GQL path expansion depth in online serving is bounded to 4 hops (`MATCH (a:Account)-[e:WireTransfer]->(b:Account)`) with query timeout `8,000ms` (`ERR-GQL-MAX-HOPS-004`).
""",
        ),
        (
            "SECTION 6: PRODUCTION INCIDENT RESPONSE & ERROR CODE RUNBOOKS (ATLAS-SRE-006)",
            """
6.1 Critical Error Code Catalog & Automated Remediation:
- `ERR-CACHE-FLOOR-2048`: Triggered when attempting to create a Gemini 2.5 Explicit Cache (`CachedContent.create`) with fewer than `2,048` tokens (`4,096` tokens on Gemini 3). Remediation: Fall back to standard prompt execution or pad/consolidate reference manuals into a unified prefix exceeding `2,048` tokens.
- `ERR-SPANNER-ABORT-109`: High contention lock abort on table `PaymentLedgerSplits`. Remediation: Apply exponential backoff starting at `15ms` (jitter `+/- 5ms`, max retries `5`) and verify that `shard_prefix_hash` (`MOD(FARM_FINGERPRINT(account_id), 64)`) prefixes the primary key.
- `ERR-ADK-LOOP-MAX-012`: `LoopAgent` critique cycle reached `max_iterations=5` without `escalate=True`. Remediation: Emit structured fallback diagnostic event `ATLAS_LOOP_CONVERGENCE_WARNING` and return the highest-scoring draft from `session.state["best_candidate_draft"]`.
- `ERR-A2A-RPC-TIMEOUT-504`: Remote A2A sub-agent failed to return a JSON-RPC `2.0` `message/send` artifact within `12,000ms`. Remediation: Trip circuit breaker `CB-A2A-REMOTE-02` for `60s` and route fallback synthesis to local `gemini-2.5-flash` agent.
""",
        ),
    ]

    # Expand with detailed operational appendices (Sections 7 through 12) so the
    # static corpus deterministically reaches ~4,600+ tokens (>18,400 chars).
    appendices = [
        (
            "SECTION 7: VERTEX AI REASONING ENGINE & SANDBOX RUNTIME QUOTAS (ATLAS-RUNTIME-007)",
            """
7.1 Reasoning Engine Container Concurrency & Autoscaling:
- Production ADK Reasoning Engines deploy with `min_instances=2`, `max_instances=40`, `concurrency=16` active async streams per replica, and CPU allocation `4 vCPU / 16 GiB RAM`.
- Cold-start initialization must complete within `12.0 seconds` (`SLA-INIT-12S`), achieved by pre-warming the `google-genai` async client pool and loading the active `CachedContent` resource name (`ATLAS_SHARED_CACHE_NAME`) from Secret Manager / Memorystore Redis at worker startup.
- Code Execution Sandboxes (`scale/sandbox`) enforce strict network egress isolation (`VPC-SC-PERIMETER-ATLAS-AI`), ephemeral disk wipe after every execution (`max_execution_time=30s`), and memory ceiling `2,048 MiB`.
""",
        ),
        (
            "SECTION 8: MEMORY BANK, SESSION PERSISTENCE & COMPACTION (ATLAS-MEM-008)",
            """
8.1 ADK Session Compaction & Context Cache Synergy:
- Long-running multi-turn sessions (`> 15` turns) enable ADK `EventsCompactionConfig(compaction_interval=10, overlap_size=2)` alongside `ContextCacheConfig(cache_intervals=10, ttl_seconds=3600, min_tokens=2048)`.
- Why `cache_intervals=10` matches `compaction_interval=10`: For 10 consecutive turns, the leading prefix (`contents[:cache_contents_count]` + `system_instruction` + `tools`) remains byte-for-byte identical, achieving a **90% token discount** on every turn via the active `CachedContent` resource (`invocations_used` increments from `1` to `10`). On turn 11, the cache refreshes cleanly to incorporate newly compacted conversation history.
""",
        ),
        (
            "SECTION 9: MODEL ARMOR, PROMPT INJECTION & DLP GUARDRAILS (ATLAS-GOV-009)",
            """
9.1 Pre-Inference & Post-Inference Inspection (`before_model_callback` / `after_model_callback`):
- Every external user prompt passes through Model Armor template `projects/atlas-security-prod/locations/us-central1/templates/ma-strict-guard-v3` prior to LLM invocation.
- Detected prompt injection, jailbreak attempts, or sensitive PII patterns (`US_SOCIAL_SECURITY_NUMBER`, `CREDIT_CARD_NUMBER`, `GCP_CREDENTIALS_JSON`) trigger immediate short-circuit rejection (`HTTP 400`, error code `ERR-MA-BLOCK-901`) by returning a synthetic `LlmResponse` directly from `before_model_callback` without billing a single Gemini model token.
""",
        ),
        (
            "SECTION 10: OBSERVABILITY, CLOUD TRACE & BIGQUERY AGENT ANALYTICS (ATLAS-OBS-010)",
            """
10.1 OpenTelemetry Span Attributes for Context Caching:
- Every ADK model call exports OpenTelemetry span `create_cache` and `generate_content` to Cloud Trace and sinks structured JSON logs to `atlas_curated_analytics.adk_telemetry_events`.
- Required telemetry fields for FinOps audit: `model`, `prompt_token_count`, `cached_content_token_count`, `uncached_prompt_tokens`, `candidates_token_count`, `cache_hit_ratio_pct`, `estimated_cost_usd`, `saved_cost_usd_90pct_discount`, and `cache_name`.
- Alert policy `ALERT-CACHE-HIT-DROP-005` pages the on-call AI Platform Engineer if the 15-minute rolling `cache_hit_ratio_pct` for Tier-0 enterprise assistants drops below `75.0%`.
""",
        ),
        (
            "SECTION 11: REGIONAL COMPLIANCE MATRIX & DATA RESIDENCY TABLE (ATLAS-COMP-011)",
            """
11.1 Sovereign Jurisdiction Mapping & Allowed Endpoints:
- North America Regulated (`JURISDICTION-US-FINRA`): Allowed regions `us-central1`, `us-east4`; mandatory CMEK key ring `kr-us-finra-hsm`; Explicit Cache maximum TTL `3600s` (60 minutes); Implicit Cache 24h in-memory isolation enabled.
- European Union GDPR (`JURISDICTION-EU-GDPR`): Allowed regions `europe-west1`, `europe-west4`; mandatory CMEK key ring `kr-eu-gdpr-hsm`; cross-continental A2A payload transfer prohibited (`ERR-COMP-CROSS-BORDER-451`).
- Asia-Pacific Financial (`JURISDICTION-APAC-MAS`): Allowed region `asia-southeast1` (Singapore); mandatory CMEK key ring `kr-apac-mas-hsm`; real-time audit log streaming to regional Cloud Storage bucket `gs://atlas-audit-apac-mas-locked` (`retention_period=220752000s` / 7 years).
""",
        ),
        (
            "SECTION 12: QUICK-REFERENCE SLA & THRESHOLD LOOKUP TABLE (ATLAS-REF-012)",
            """
12.1 Consolidated Numeric Thresholds (Canonical Ground-Truth):
- Tier-0 Payment Ledger RTO / RPO: `RTO = 45 seconds`, `RPO = 0 seconds` (Spanner `nam11`) / `5 seconds` (BigQuery replication).
- Cloud Armor Rate Limit Threshold: `12,500 requests/second` per `/24` subnet (`X-Atlas-Throttle-Reason: CA-RATE-LIMIT-12500`).
- Primary CMEK Rotation Interval: `30 days` (`2,592,000 seconds`); emergency break-glass rotation `180 seconds` (`ERR-KMS-409-COMPROMISE`).
- Explicit Context Cache Default TTL: `60 minutes` (`3600 seconds`), with **90% discount** on cached tokens for Gemini 2.5+ (`$0.015 / 1M` vs. `$0.150 / 1M` on `gemini-2.5-flash`).
- Explicit Cache Hourly Break-Even Threshold on `gemini-2.5-flash`: **8 requests per hour** (`7.41` exact break-even ratio at `$1.00 / 1M tokens / hour` storage vs. `$0.135 / 1M tokens` saved per hit).
- Gemini 2.5 Minimum Cacheable Prefix Floor: **`2,048 tokens`** (`ERR-CACHE-FLOOR-2048`); Gemini 3 minimum floor: **`4,096 tokens`**.
- Privileged Sub-Agent Impersonated Token Lifetime: `600 seconds` (10 minutes), maximum hop depth `2` (`ERR-IAM-HOP-LIMIT-802`).
""",
        ),
    ]

    # Combine and add a deterministic service registry catalog table so total
    # character length is ~18,800 chars (~4,700 tokens), safely >2x the 2,048-token floor
    # and even above the 4,096-token floor.
    catalog_rows = [
        "=== APPENDIX A: PROJECT ATLAS MICROSERVICE & AGENT REGISTRY CATALOG (60 PRODUCTION SERVICES) ==="
    ]
    for idx in range(1, 61):
        tier = "Tier-0" if idx <= 15 else ("Tier-1" if idx <= 40 else "Tier-2")
        region = "us-central1+us-east4" if idx <= 15 else "us-central1"
        rto = "45s" if idx <= 15 else ("15m" if idx <= 40 else "4h")
        model = (
            "gemini-2.5-pro"
            if idx % 5 == 0
            else ("gemini-2.5-flash" if idx % 2 == 0 else "gemini-2.5-flash-lite")
        )
        catalog_rows.append(
            f"- Service SVC-ATLAS-{idx:03d} | Classification: {tier} | Active Region: {region} "
            f"| Target RTO: {rto} | Assigned Model: {model} | CMEK Policy: KMS-KEY-ATLAS-DATA-V4 "
            f"| Cache Strategy: {'Explicit-60m-TTL' if idx <= 30 else 'Implicit-Prefix-90pct'}"
        )

    body = "\n".join(
        f"================================================================================\n"
        f"{title}\n"
        f"================================================================================\n"
        f"{content.strip()}\n"
        for title, content in (base_sections + appendices)
    )
    return (
        "# PROJECT ATLAS ENTERPRISE ARCHITECTURE, SECURITY & SRE REFERENCE MANUAL (v4.2)\n\n"
        + body
        + "\n\n"
        + "\n".join(catalog_rows)
    )


SYNTHETIC_ENTERPRISE_MANUAL: str = _build_enterprise_manual_sections()


def build_full_static_prefix() -> str:
    """Returns the combined System Instruction + Reference Manual (~4,700 tokens)."""
    return (
        f"{SYSTEM_INSTRUCTION_PREFIX.strip()}\n\n"
        f"--- BEGIN STATIC ENTERPRISE REFERENCE MANUAL (CACHEABLE PREFIX) ---\n"
        f"{SYNTHETIC_ENTERPRISE_MANUAL}\n"
        f"--- END STATIC ENTERPRISE REFERENCE MANUAL ---"
    )


def estimate_token_count(text: str) -> int:
    """Returns standard ~4 chars/token estimate used by ADK GeminiContextCacheManager."""
    return len(text) // 4


BENCHMARK_QUERIES: list[BenchmarkQuery] = [
    {
        "id": "Q1",
        "title": "Disaster Recovery RTO & RPO (Section 1.1)",
        "question": (
            "What are the exact RTO and RPO targets for Tier-0 Mission-Critical "
            "Workloads in Project Atlas, and which regions are used?"
        ),
        "expected_keyword": "45",
        "target_section": "Section 1.1 (ATLAS-ARCH-001)",
    },
    {
        "id": "Q2",
        "title": "Explicit Cache Break-Even & Default TTL (Section 4.2)",
        "question": (
            "According to Policy ATLAS-FIN-CACHE-104, what is the default TTL for "
            "Explicit Context Caching, what percentage discount applies on Gemini 2.5, "
            "and how many requests per hour are required to break even on gemini-2.5-flash?"
        ),
        "expected_keyword": "8",
        "target_section": "Section 4.2 (ATLAS-FIN-CACHE-104)",
    },
    {
        "id": "Q3",
        "title": "CMEK Rotation & Break-Glass SLA (Section 2.1)",
        "question": (
            "What is the standard rotation period for KMS-KEY-ATLAS-DATA-V4 and "
            "how fast must emergency break-glass rotation (ERR-KMS-409-COMPROMISE) complete?"
        ),
        "expected_keyword": "180",
        "target_section": "Section 2.1 (ATLAS-SEC-002)",
    },
]
