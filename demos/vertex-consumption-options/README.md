# ⚡ Vertex AI & Gemini Enterprise Consumption Options Demo (`demos/vertex-consumption-options`)

> **Tags:** `#cost-optimization` `#vertex-ai` `#consumption-options` `#priority-paygo` `#flex-paygo` `#provisioned-throughput` `#batch-inference` `#finops` `#quota-management`  
> *"Tailor your Gemini serving infrastructure to the traffic pattern: dedicated SLA baseload, on-demand bursting, priority queueing, or 50% discounted deferred execution."*

This production demo reference architecture showcases **how and when to use all 5 Gemini consumption options** available on Google Cloud Vertex AI and the Gemini Enterprise Agent Platform. Grounded in **NotebookLM Partition P1 (`52c2b8dc-d9f0-430a-8db2-00cf11c6a825`)** and official Google Cloud architecture guides, it includes a unified client, dynamic SLA router, FinOps calculator, Google ADK middleware, CLI benchmark, and full visual Web UI.

---

## 🎯 The 5 Consumption Options Compared

| Option | Best For | Pricing Model | Multiplier / Cost | Key HTTP Request Headers & APIs | Response Telemetry (`traffic_type`) |
| :--- | :--- | :---: | :---: | :--- | :--- |
| **🛡️ Provisioned Throughput** | Critical, steady-state, always-on baseload needing an SLA | Commitment-based | Term fixed GSU rate (`$2.74`–`$7.14`/hr) | `X-Vertex-AI-LLM-Shared-Request-Type: dedicated` | `PROVISIONED_THROUGHPUT` |
| **⚖️ Standard PayGo** | Default everyday operations with variable traffic demand | Per-token | `1.0x` (Baseline) | Default (or `X-Vertex-AI-LLM-Shared-Request-Type: shared`) | `ON_DEMAND` |
| **⚡ Priority PayGo** | Important workloads requiring higher reliability & burst limits | Per-token | `~1.8x` (Premium) | `X-Vertex-AI-LLM-Shared-Request-Type: priority` | `ON_DEMAND_PRIORITY` |
| **⏳ Flex PayGo (Deferred)** | Latency-tolerant tasks that trade response speed for lower cost | Per-token | **`0.5x` (50% discount)** | `X-Vertex-AI-LLM-Shared-Request-Type: flex`<br>`X-Server-Timeout: 600` | `ON_DEMAND_FLEX` |
| **📦 Batch Inference** | Large-scale offline async processing (summaries, tagging, ETL) | Per-token | **`0.5x` (50% discount)** | SDK: `client.batches.create(...)`<br>API: `batchPredictionJobs.create` | Asynchronous Job State |

---

## 🏛️ Recommended Enterprise Hybrid Architecture

Enterprises combine these 5 mechanisms to balance cost, performance, and reliability:

```mermaid
flowchart TD
    Q["Incoming Workload / Query"]

    subgraph ROUTER["Intelligent Consumption Router (consumption_router.py)"]
        DECIDE{"Classify Workload & SLA"}
    end

    subgraph SERVING["Vertex AI Gemini Infrastructure"]
        PT["🛡️ Provisioned Throughput<br/>(Reserved GSUs • Dedicated SLA)"]
        STD["⚖️ Standard PayGo<br/>(Dynamic Shared Quota • 1.0x)"]
        PRIO["⚡ Priority PayGo<br/>(High-Precedence Queue • 1.8x)"]
        FLEX["⏳ Flex PayGo<br/>(Sheddable Off-Peak Queue • 50% Off)"]
        BATCH["📦 Batch Prediction<br/>(Cloud Storage / BigQuery • 50% Off)"]
    end

    Q --> DECIDE

    DECIDE -- "Baseload with Active GSU Commitment" --> PT
    DECIDE -- "Everyday Interactive Traffic" --> STD
    STD -. "Contention / 429 Error" .-> PRIO
    DECIDE -- "VIP / Revenue-Critical Transaction" --> PRIO
    DECIDE -- "Latency-Tolerant (< 30 min)" --> FLEX
    DECIDE -- "Massive Offline Bulk (> 1,000 items)" --> BATCH
```

---

## 💻 Code Examples: How to Trigger Each Option

### 1. Priority PayGo (`google-genai` Python SDK)
Add the priority header on the `global` endpoint to route into the high-precedence queue:

```python
from google import genai
from google.genai import types

client = genai.Client(vertexai=True, project="your-project-id", location="global")

response = client.models.generate_content(
    model="gemini-2.5-flash",
    contents="Authorize high-value transaction #9948.",
    config=types.GenerateContentConfig(
        http_options=types.HttpOptions(
            headers={
                "X-Vertex-AI-LLM-Request-Type": "shared",
                "X-Vertex-AI-LLM-Shared-Request-Type": "priority",
            }
        )
    ),
)

print(response.text)
# Inspect returned telemetry:
print(f"Traffic Type: {response.usage_metadata.traffic_type}")  # ON_DEMAND_PRIORITY
```

### 2. Flex PayGo (50% Discount via `curl`)
```bash
curl -X POST \
  -H "Authorization: Bearer $(gcloud auth print-access-token)" \
  -H "Content-Type: application/json; charset=utf-8" \
  -H "X-Server-Timeout: 600" \
  -H "X-Vertex-AI-LLM-Request-Type: shared" \
  -H "X-Vertex-AI-LLM-Shared-Request-Type: flex" \
  "https://aiplatform.googleapis.com/v1/projects/PROJECT_ID/locations/global/publishers/google/models/gemini-2.5-flash:generateContent" \
  -d '{
    "contents": [{"role": "user", "parts": [{"text": "Translate 5,000 items offline."}]}]
  }'
```

### 3. Provisioned Throughput (Strict Dedicated Quota Enforcement)
```python
# Pass 'dedicated' to guarantee that requests never accidentally spill over to PayGo
response = client.models.generate_content(
    model="gemini-2.5-pro-001",
    contents="Steady-state query.",
    config=types.GenerateContentConfig(
        http_options=types.HttpOptions(
            headers={
                "X-Vertex-AI-LLM-Request-Type": "dedicated",
                "X-Vertex-AI-LLM-Shared-Request-Type": "dedicated",
            }
        )
    ),
)
```

---

## 🚀 Quickstart & How to Run

### 1. One-Command CLI Benchmark (`demo.py`)
Runs 5 real-world scenarios side-by-side with an executive comparison matrix:

```bash
cd demos/vertex-consumption-options
uv run python demo.py          # Runs in instant mock simulation mode (no GCP cost)
uv run python demo.py --live   # Runs against live Vertex AI API
uv run python demo.py --model gemini-2.5-pro
```

### 2. Interactive Web Dashboard (`web_ui.py`)
Launches the FastAPI studio on `127.0.0.1:8082` (with automated VS Code Remote SSH port forwarding):

```bash
cd demos/vertex-consumption-options
uv run python web_ui.py
```
Open **`http://localhost:8082`** to access:
- **Option Inspector & Prompt Dispatcher:** Test prompts and inspect returned `traffic_type` telemetry and headers.
- **Traffic Burst & 429 Simulator:** Simulate high cluster contention and watch Priority PayGo maintain 99.5% completion while Standard PayGo experiences 429 dropouts.
- **FinOps ROI & PT Break-Even Calculator:** Adjust token volume sliders to calculate exact monthly dollar savings and discover your GSU break-even inflection point.

### 3. Running Automated Tests
```bash
cd demos/vertex-consumption-options
uv run pytest tests/ -v
```

---

## 📚 Official Documentation Links

| Resource | Official Documentation Link | Primary Topic |
| :--- | :--- | :--- |
| **Consumption Options** | [Vertex AI Consumption Options Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/deploy/consumption-options) | 5 Options, Strategy & SLA comparison |
| **Standard PayGo** | [Standard PayGo & Usage Tiers](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/standard-paygo) | Dynamic Shared Quota (DSQ), 30-day spend tiers |
| **Priority PayGo** | [Priority PayGo Guide](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/priority-paygo) | Header configuration, 1.8x premium, global endpoint |
| **Flex PayGo** | [Flex PayGo Guide](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/flex-paygo) | 50% discount, sheddable deferred processing |
| **Provisioned Throughput** | [Provisioned Throughput (GSUs)](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/provisioned-throughput/overview) | Generative AI Scale Units, term commitments, SLAs |
| **Batch Inference** | [Batch Prediction API](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/batch-inference) | Asynchronous bulk processing with GCS and BigQuery |
