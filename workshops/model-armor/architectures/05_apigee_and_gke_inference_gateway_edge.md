# Architecture 05 — Apigee & GKE Inference Gateway Edge Protection

```mermaid
flowchart LR
    CLIENT["External Client"] --> APIGEE["Apigee Proxy<br/>(SanitizeUserPrompt Shared Flow)"]
    APIGEE --> GKE_GW["GKE Inference Gateway<br/>(ext_proc Model Armor Callout)"]
    GKE_GW --> VLLM["Self-Hosted Gemma / Llama GPU Pod"]
```

- **References:**
  - [https://docs.cloud.google.com/model-armor/model-armor-apigee-integration](https://docs.cloud.google.com/model-armor/model-armor-apigee-integration)
  - [https://docs.cloud.google.com/model-armor/model-armor-gke-integration](https://docs.cloud.google.com/model-armor/model-armor-gke-integration)
