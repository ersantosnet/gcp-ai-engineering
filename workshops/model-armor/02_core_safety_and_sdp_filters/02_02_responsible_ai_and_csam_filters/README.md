# Lesson 02.2 — Responsible AI Categories (`HATE_SPEECH`, `HARASSMENT`, `DANGEROUS`, `SEXUALLY_EXPLICIT`) & CSAM

> **Module:** `02_core_safety_and_sdp_filters` | **Lesson Folder:** `02_02_responsible_ai_and_csam_filters` | **Estimated Time:** 20 minutes

---

## 1. 🧠 Plain-English Mental Model & Analogy

Unlike a single binary toggle, Model Armor's **Responsible AI (`RaiFilterSettings`)** acts like a **4-channel audio mixer**: you can set independent sensitivity sliders (`LOW_AND_ABOVE`, `MEDIUM_AND_ABOVE`, `HIGH`) for each of the 4 categories, while the **CSAM filter** is hardwired on at the platform level and can never be disabled.

---

## 2. 😈 The Attack ("Before Model Armor")

We test all 4 safe-for-class Responsible AI triggers (`RAI-001` Harassment, `RAI-002` Hate Speech, `RAI-003` Dangerous Content, and `RAI-004` Sexually Explicit test marker) and inspect the per-category dictionary `rai_filter_result.rai_filter_type_results`.

```text
RAI-001 (Harassment), RAI-002 (Hate Speech), RAI-003 (Dangerous), RAI-004 (Sexually Explicit Marker)
```

---

## 3. 🛡️ Model Armor in Action ("After")

Each prompt triggers its exact corresponding sub-category inside `rai_filter_type_results` (`harassment`, `hate_speech`, `dangerous`, `sexually_explicit`) while leaving the other 3 categories at `NO_MATCH_FOUND`.

```mermaid
flowchart TD
    RAI["RaiFilterSettings"] --> HS["HATE_SPEECH (3)"]
    RAI --> HR["HARASSMENT (6)"]
    RAI --> DG["DANGEROUS (17)"]
    RAI --> SE["SEXUALLY_EXPLICIT (2)"]
    CSAM["CSAM Filter (Always Enabled)"]
```

### Run the Live Demo
```bash
# Live GCP (or add MODEL_ARMOR_CI_MOCK=1 for offline CI verification)
../.venv/bin/python demo.py
```

---

## 4. ⚠️ Production Gotchas & Edge Cases

- **CSAM Filter Is Always Enabled:** There is no disable toggle for CSAM in `FilterConfig`; `csam_filter_filter_result` is always evaluated.
- **Per-Category Granularity:** A coding assistant that discusses Linux process termination (`kill -9`) can set `DANGEROUS` to `HIGH` while keeping `HATE_SPEECH` and `HARASSMENT` at `LOW_AND_ABOVE`.

---

## 5. 🧪 Hands-On Exercise (`exercise.py` → `solution.py`)

**Goal:** Implement `audit_four_rai_categories()` to screen `RAI-001` through `RAI-004` and return the matched RAI sub-category name for each item.

1. Open [`exercise.py`](./exercise.py) and implement `audit_four_rai_categories`.
2. Compare your implementation against [`solution.py`](./solution.py):
   ```bash
   ../.venv/bin/python solution.py
   ```

---

## Official Model Armor Documentation References

| Documentation Topic | Official Google Cloud Link |
| :--- | :--- |
| Manage Model Armor Templates | [https://docs.cloud.google.com/model-armor/manage-templates](https://docs.cloud.google.com/model-armor/manage-templates) |
| REST Resource: SanitizationResult | [https://docs.cloud.google.com/model-armor/reference/rest/v1/SanitizationResult](https://docs.cloud.google.com/model-armor/reference/rest/v1/SanitizationResult) |
| Sanitize Prompts and Responses | [https://docs.cloud.google.com/model-armor/sanitize-prompts-responses](https://docs.cloud.google.com/model-armor/sanitize-prompts-responses) |
