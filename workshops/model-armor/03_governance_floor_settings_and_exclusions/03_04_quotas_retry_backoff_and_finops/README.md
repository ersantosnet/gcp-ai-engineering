# Lesson 03.4 — Quotas, Retry Backoff (`429`/`503`), & Token FinOps Calculator (`2M Free + $0.10/1M`)

> **Module:** `03_governance_floor_settings_and_exclusions` | **Lesson Folder:** `03_04_quotas_retry_backoff_and_finops` | **Estimated Time:** 20 minutes

---

## 1. 🧠 Plain-English Mental Model & Analogy

In production, security guardrails sit on the critical path of every user request. You need two numbers at your fingertips: **resilience under burst load** (exponential backoff with full jitter on `429 RESOURCE_EXHAUSTED` / `503 UNAVAILABLE`) and **monthly FinOps cost** (the first **2 million tokens/month are \$0.00 free**, then **\$0.10 per 1M tokens** across `sanitizeUserPrompt` and `sanitizeModelResponse`).

---

## 2. 😈 The Attack ("Before Model Armor")

A burst traffic spike triggers transient `429 RESOURCE_EXHAUSTED` responses, and an architecture review asks how much Model Armor will cost for 50M vs 500M monthly tokens compared to LLM inference costs.

```text
Monthly Cost = max(0, total_tokens - 2_000_000) / 1_000_000 * $0.10
```

---

## 3. 🛡️ Model Armor in Action ("After")

We test `call_with_backoff()` against simulated transient `ResourceExhausted` exceptions and compute exact monthly Model Armor costs across workload tiers.

```mermaid
flowchart LR
    REQ["Sanitize Call"] --> API{{"Model Armor API"}}
    API -->|"200 OK"| OK["Return Verdict"]
    API -->|"429 / 503"| BO["call_with_backoff()<br/>(Exponential Backoff + Full Jitter)"]
    BO --> API
```

### Run the Live Demo
```bash
# Live GCP (or add MODEL_ARMOR_CI_MOCK=1 for offline CI verification)
../.venv/bin/python demo.py
```

---

## 4. ⚠️ Production Gotchas & Edge Cases

- **Both Directions Count Toward Token Volume:** Remember to sum both inbound prompt tokens (`sanitizeUserPrompt`) and outbound response tokens (`sanitizeModelResponse`) when estimating monthly usage.
- **Never Fail Open Silently in Regulated Workloads:** If retries are exhausted, return a controlled policy error rather than bypassing sanitization.

---

## 5. 🧪 Hands-On Exercise (`exercise.py` → `solution.py`)

**Goal:** Implement `estimate_finops_and_verify_retry()` to calculate monthly Model Armor cost for a given token volume and recover from 2 transient `429 ResourceExhausted` errors.

1. Open [`exercise.py`](./exercise.py) and implement `estimate_finops_and_verify_retry`.
2. Compare your implementation against [`solution.py`](./solution.py):
   ```bash
   ../.venv/bin/python solution.py
   ```

---

## Official Model Armor Documentation References

| Documentation Topic | Official Google Cloud Link |
| :--- | :--- |
| Model Armor Quotas & Limits | [https://docs.cloud.google.com/model-armor/quotas](https://docs.cloud.google.com/model-armor/quotas) |
| Model Armor Retry Strategy | [https://docs.cloud.google.com/model-armor/retry-strategy](https://docs.cloud.google.com/model-armor/retry-strategy) |
| Model Armor Billing Questions & Pricing | [https://docs.cloud.google.com/model-armor/billing-questions](https://docs.cloud.google.com/model-armor/billing-questions) |
| Model Armor Resources Overview | [https://docs.cloud.google.com/model-armor/resources](https://docs.cloud.google.com/model-armor/resources) |
