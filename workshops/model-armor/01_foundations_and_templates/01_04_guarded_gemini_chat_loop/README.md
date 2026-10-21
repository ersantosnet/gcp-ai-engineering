# Lesson 01.4 — Building a Guarded Gemini Chat Loop (Explicit vs. Inline `ModelArmorConfig`)

> **Module:** `01_foundations_and_templates` | **Lesson Folder:** `01_04_guarded_gemini_chat_loop` | **Estimated Time:** 20 minutes

---

## 1. 🧠 Plain-English Mental Model & Analogy

You can wire Model Armor into a Gemini application in **two ways**:
1. **Inline (`types.ModelArmorConfig`)**: Tell Vertex AI Gemini to run your prompt and response templates automatically inside `generate_content`.
2. **Explicit Pre/Post (`sanitize_user_prompt` + `sanitize_model_response`)**: Call Model Armor directly in Python so you can inspect per-filter metadata or substitute SDP de-identified text before calling any LLM.

---

## 2. 😈 The Attack ("Before Model Armor")

A developer passes both `model_armor_config` and `safety_settings` inside `GenerateContentConfig`, causing Vertex AI to reject the call with `400 INVALID_ARGUMENT` because the two settings are mutually exclusive.

```text
GenerateContentConfig(model_armor_config=..., safety_settings=...) -> 400 INVALID_ARGUMENT
```

---

## 3. 🛡️ Model Armor in Action ("After")

Using `GuardedGeminiChat` from `ma_lab.gemini`, we verify the mutual-exclusivity rule, block inbound attacks (`PI-001`), forward SDP-redacted prompts (`SDP-001`), and intercept unsafe model outputs (`URI-002`).

```mermaid
flowchart LR
    P["User Prompt"] --> S1["sanitize_user_prompt<br/>(prompt_template_name)"]
    S1 -->|"Clean / Redacted"| GEM["Vertex AI Gemini<br/>(gemini-3.8-flash)"]
    GEM --> S2["sanitize_model_response<br/>(response_template_name)"]
    S2 -->|"Clean"| OUT["Safe Reply"]
```

### Run the Live Demo
```bash
# Live GCP (or add MODEL_ARMOR_CI_MOCK=1 for offline CI verification)
../.venv/bin/python demo.py
```

---

## 4. ⚠️ Production Gotchas & Edge Cases

- **Mutual Exclusivity in `google-genai`:** When `model_armor_config` is supplied in `GenerateContentConfig`, `safety_settings` and `civic_integrity` MUST NOT be supplied.
- **Inspecting Inline Blocks:** When Vertex AI blocks a prompt or response via inline `ModelArmorConfig`, inspect `candidate.finish_reason == 'MODEL_ARMOR'`.

---

## 5. 🧪 Hands-On Exercise (`exercise.py` → `solution.py`)

**Goal:** Implement `run_guarded_chat_scenarios()` to test a clean turn, a blocked prompt turn, a blocked response turn, and prove that supplying `safety_settings` alongside `model_armor_config` raises `ValueError`.

1. Open [`exercise.py`](./exercise.py) and implement `run_guarded_chat_scenarios`.
2. Compare your implementation against [`solution.py`](./solution.py):
   ```bash
   ../.venv/bin/python solution.py
   ```

---

## Official Model Armor Documentation References

| Documentation Topic | Official Google Cloud Link |
| :--- | :--- |
| Model Armor Vertex AI Integration | [https://docs.cloud.google.com/model-armor/model-armor-vertex-integration](https://docs.cloud.google.com/model-armor/model-armor-vertex-integration) |
| Sanitize Prompts and Responses | [https://docs.cloud.google.com/model-armor/sanitize-prompts-responses](https://docs.cloud.google.com/model-armor/sanitize-prompts-responses) |
| Best Practices for Model Armor | [https://docs.cloud.google.com/model-armor/best-practices](https://docs.cloud.google.com/model-armor/best-practices) |
