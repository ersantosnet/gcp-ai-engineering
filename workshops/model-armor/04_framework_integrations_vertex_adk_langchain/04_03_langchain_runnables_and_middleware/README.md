# Lesson 04.3 — LangChain Integration: `ModelArmorSanitizePromptRunnable`, `ModelArmorSanitizeResponseRunnable`, & `ModelArmorMiddleware`

> **Module:** `04_framework_integrations_vertex_adk_langchain` | **Lesson Folder:** `04_03_langchain_runnables_and_middleware` | **Estimated Time:** 20 minutes

---

## 1. 🧠 Plain-English Mental Model & Analogy

In **LangChain Expression Language (LCEL)**, chains are built like Unix pipes (`prompt_guard | llm | response_guard`). `langchain_google_community.model_armor` provides drop-in Runnables and `ModelArmorMiddleware` with a critical `fail_open` switch (`fail_open=False` raises `ModelArmorBlockError` to halt execution; `fail_open=True` logs and continues).

---

## 2. 😈 The Attack ("Before Model Armor")

An LCEL pipeline receives a prompt injection (`PI-001`) or an LLM stage outputs a phishing URL (`URI-001`).

```text
chain = ModelArmorSanitizePromptRunnable(...) | llm_runnable | ModelArmorSanitizeResponseRunnable(...)
```

---

## 3. 🛡️ Model Armor in Action ("After")

We build a composable LCEL chain with `ModelArmorSanitizePromptRunnable` and `ModelArmorSanitizeResponseRunnable`, plus `ModelArmorMiddleware`, comparing `fail_open=False` (strict blocking) vs `fail_open=True` (audit pass-through).

```mermaid
flowchart LR
    IN["Input String"] --> PR["ModelArmorSanitizePromptRunnable<br/>(fail_open=False)"]
    PR --> LLM["RunnableLambda / ChatVertexAI"]
    LLM --> RR["ModelArmorSanitizeResponseRunnable<br/>(fail_open=False)"]
    RR --> OUT["Safe Output"]
```

### Run the Live Demo
```bash
# Live GCP (or add MODEL_ARMOR_CI_MOCK=1 for offline CI verification)
../.venv/bin/python demo.py
```

---

## 4. ⚠️ Production Gotchas & Edge Cases

- **`fail_open=False` in Production:** Always set `fail_open=False` for untrusted external inputs so a `MATCH_FOUND` verdict raises immediately instead of passing the attack into the LLM.
- **SDP Redaction in LangChain Runnables:** When paired with an SDP Advanced template (`ma-ws-sdp-advanced`), `ModelArmorSanitizePromptRunnable` can forward the de-identified text down the LCEL pipe.

---

## 5. 🧪 Hands-On Exercise (`exercise.py` → `solution.py`)

**Goal:** Implement `run_langchain_model_armor_pipeline()` to verify LCEL prompt blocking (`fail_open=False`), response blocking, and SDP redaction forwarding.

1. Open [`exercise.py`](./exercise.py) and implement `run_langchain_model_armor_pipeline`.
2. Compare your implementation against [`solution.py`](./solution.py):
   ```bash
   ../.venv/bin/python solution.py
   ```

---

## Official Model Armor Documentation References

| Documentation Topic | Official Google Cloud Link |
| :--- | :--- |
| Model Armor LangChain Integration | [https://docs.cloud.google.com/model-armor/model-armor-langchain-integration](https://docs.cloud.google.com/model-armor/model-armor-langchain-integration) |
| Model Armor Integrations Overview | [https://docs.cloud.google.com/model-armor/integrations](https://docs.cloud.google.com/model-armor/integrations) |
| Sanitize Prompts and Responses | [https://docs.cloud.google.com/model-armor/sanitize-prompts-responses](https://docs.cloud.google.com/model-armor/sanitize-prompts-responses) |
