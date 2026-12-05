# Lesson 02.3 — Multimodal Gemini (`AI.GENERATE`) & Native Image SQL Transforms

**Module:** [Module 02 — Unstructured & Multimodal Processing](../README.md)
**Industry Vertical:** Insurance Claims & Media (`bq_ai_workshop.insurance_claims_objects`, `gs://cloud-samples-data/bigquery/tutorials/cymbal-pets/images/*.png`, `insurance_bumper_damage.png`, `claims_call_center_001.wav`)
**Runtime Contract:** BigQuery (`US`), Multimodal Gemini (`gemini-3.8-flash`), `ML.DECODE_IMAGE` / `ML.RESIZE_IMAGE` / `ML.CONVERT_COLOR_SPACE` / `ML.CONVERT_IMAGE_TYPE`, `ML.ANNOTATE_IMAGE` (`CLOUD_AI_VISION_V1`), `bq_ai_lab` guarded runner (`maximum_bytes_billed >= 50 MiB`)
**Companion Hubs:** [Lecture 02](../../lectures/02_unstructured_multimodal_and_document_intelligence.md) · [ADR 02](../../architectures/02_unstructured_objectref_and_docai_adr.md) · [Cheatsheet 02](../../cheatsheets/02_unstructured_objectref_and_docai_reference.md) · [Setup Compass](../../00_setup_and_bigquery_ai_compass.ipynb)

## 💡 Why This Matters

Modern insurance claims desks and retail merchandising teams do not analyze text and pixels in separate silos. A claims adjuster needs Gemini to inspect an auto-collision bumper photo *simultaneously* alongside the structured policy deductible and adjuster notes—returning a strongly typed severity verdict and repair estimate right inside SQL. At the same time, computer vision teams running imported TensorFlow or ONNX models (or Cloud Vision label detection) need deterministic pixel-level preprocessing (`decode -> resize -> color space -> dtype`) executed in parallel across BigQuery slots without pulling raw images onto a local laptop.

This lesson bridges both multimodal paths natively in GoogleSQL:

1. **Multimodal Gemini Reasoning (`AI.GENERATE` / `AI.IF` / `AI.CLASSIFY` over `ObjectRefRuntime`):** Pass `(prompt, OBJ.GET_ACCESS_URL(object_ref, 'r'))` directly to `gemini-3.8-flash` to reason jointly across PNG damage photos, PDF filings, WAV audio clips, and relational columns.
2. **Native SQL Image Tensor Transforms:** Preprocess Object Table `data` bytes in-warehouse with `ML.DECODE_IMAGE`, `ML.RESIZE_IMAGE`, `ML.CONVERT_COLOR_SPACE`, and `ML.CONVERT_IMAGE_TYPE`.
3. **Structured Cloud Vision Annotations (`ML.ANNOTATE_IMAGE`):** Bind a `CLOUD_AI_VISION_V1` remote model for deterministic label detection, OCR, logo detection, and safe-search signals over GCS Object Tables.

## 🎯 Learning Objectives

By the end of this lesson, you will be able to:

1. Invoke multimodal `AI.GENERATE` with constrained `output_schema` and single-`STRUCT` `AI.IF((...))` over `ObjectRefRuntime` image and media references (`OBJ.GET_ACCESS_URL(ref, 'r')`).
2. Compare generative visual reasoning (`AI.GENERATE` on `gemini-3.8-flash`) against deterministic Vision API tagging (`ML.ANNOTATE_IMAGE` via `CLOUD_AI_VISION_V1`).
3. Build a distributed SQL image preprocessing pipeline (`ML.DECODE_IMAGE` -> `ML.RESIZE_IMAGE` -> `ML.CONVERT_COLOR_SPACE` -> `ML.CONVERT_IMAGE_TYPE`) over a BigLake Object Table without triggering `AS ref` shadowing.
4. Budget multimodal image token consumption and tensor memory footprint before scaling vision queries across thousands of GCS images.

## 🧠 Intuition First

### Image Tensor Memory vs. Vision Token Budget

- **What it does:** Contrasts pixel tensor memory (`H x W x C x 8 bytes` for decoded `FLOAT64` arrays inside `ML.DECODE_IMAGE` / `ML.RESIZE_IMAGE`) against Gemini's fixed-tile visual tokenization (`~258` input tokens per standard-resolution image passed via `OBJ.GET_ACCESS_URL`).
- **Why you care:** Decoding raw `4000 x 3000` RGB images into BigQuery `FLOAT64` arrays produces `~288 MB` of in-memory array payload per image (exceeding BigQuery's `100 MB` row limit), whereas resizing down to `224 x 224` shrinks each tensor by `~240x` to `~1.2 MB`. Meanwhile, passing an `ObjectRefRuntime` image to `AI.GENERATE` uses ~`258` visual tokens regardless of whether you write prose or constrained JSON.
- **Knob to turn:** Resize vision tensors immediately with `ML.RESIZE_IMAGE(ML.DECODE_IMAGE(data), 224, 224, FALSE)` before passing to downstream CV models, and restrict multimodal `AI.GENERATE` rows with structured `WHERE` filters first.
- **Formula:**

$$M_{\text{tensor}} = H \cdot W \cdot C \cdot b_{\text{dtype}}, \qquad T_{\text{multimodal}} = N \cdot \left(T_{\text{text}} + k_{\text{img}} \cdot T_{\text{tile}}\right)$$

- **Python intuition:**

```python
import numpy as np

# Compare raw 1024x1024 FLOAT64 tensor vs resized 224x224 FLOAT64 vs INT64 tensor bytes
raw_mb = (1024 * 1024 * 3 * 8) / (1024**2)      # 24.0 MiB/image
resized_mb = (224 * 224 * 3 * 8) / (1024**2)    # 1.15 MiB/image (~20.9x smaller)
# Multimodal Gemini token budget for 1,000 claims x (1 image @ 258 tokens + 120 prompt tokens)
total_tokens = 1_000 * (258 + 120)              # 378,000 input tokens
```

- **Worked example:** Resizing a `1024 x 1024` RGB image down to `224 x 224` reduces BigQuery's per-row `STRUCT<dimensions ARRAY<INT64>, values ARRAY<FLOAT64>>` flattened pixel array from `24.0 MiB` down to `1.15 MiB`—comfortably inside BigQuery's row limits for imported ResNet/MobileNet inference while preserving spatial aspect ratio when `preserve_aspect_ratio => TRUE` is chosen.
- **Go deeper:** [Math for AI Concept Index](../../../../learning/00-math-for-ai/concept_index.md) · [Images as Tokens (`20/01`)](../../../../learning/20-multimodal-ai/01_images_as_tokens.ipynb) · [Vision-Language Models (`20/02`)](../../../../learning/20-multimodal-ai/02_vision_language_models.ipynb) · [Gemini Multimodal on GCP (`20/06`)](../../../../learning/20-multimodal-ai/06_scale_on_gcp_gemini_multimodal.ipynb)

## Architecture & Dual Vision Processing Paths

```mermaid
flowchart LR
    Obj["BigLake Object Table or ObjectRef Table"] --> PathA{"Semantic Reasoning or Pixel/API Pipeline?"}
    PathA -->|"Multimodal Q and A or Triage"| Gem["OBJ.GET_ACCESS_URL -> AI.GENERATE gemini-3.8-flash"]
    PathA -->|"Deterministic Cloud Vision Labels"| Vis["CREATE MODEL CLOUD_AI_VISION_V1 -> ML.ANNOTATE_IMAGE"]
    PathA -->|"CV Model Tensor Prep"| Dec["ML.DECODE_IMAGE -> ML.RESIZE_IMAGE -> ML.CONVERT_COLOR_SPACE"]
    Dec --> Conv["ML.CONVERT_IMAGE_TYPE FLOAT64 <-> INT64"]
    Gem --> Out["Typed Visual Damage Assessment and Catalog Enrichment"]
    Vis --> Out
    Conv --> Out
```

### Selecting the Right Multimodal & Image Primitive

| Capability | SQL Function | Input Type | Output | Best Use Case |
| :--- | :--- | :--- | :--- | :--- |
| **Multimodal Reasoning & Structured Extraction** | `AI.GENERATE` / `AI.IF` / `AI.CLASSIFY` | `STRUCT` combining text + `OBJ.GET_ACCESS_URL(ref, 'r')` | Typed `STRUCT` (`output_schema`), `BOOL`, or category label | Joint inspection of bumper damage photo + policy reserve + adjuster notes |
| **Image Tensor Decoding** | `ML.DECODE_IMAGE(data)` | Object Table `data` (`BYTES`) | `STRUCT<dimensions ARRAY<INT64>, values ARRAY<FLOAT64>>` (`[H, W, C]` dims + flattened `[0, 1)` pixels; Enterprise/Enterprise Plus reservation required) | Entry stage for in-warehouse vision preprocessing |
| **Tensor Resizing** | `ML.RESIZE_IMAGE(img, H, W, preserve_aspect)` | Decoded image `STRUCT` | Resized `STRUCT<dimensions ARRAY<INT64>, values ARRAY<FLOAT64\|INT64>>` | Matching `224 x 224` or `299 x 299` input shapes for ONNX/TF vision models |
| **Color Space Conversion** | `ML.CONVERT_COLOR_SPACE(img, 'HSV')` | Decoded image `STRUCT` | Converted `STRUCT<dimensions ARRAY<INT64>, values ARRAY<FLOAT64>>` (`HSV`, `YIQ`, `RGB`, `GRAYSCALE`) | Lighting-invariant color/hue feature engineering |
| **Pixel Type Conversion** | `ML.CONVERT_IMAGE_TYPE(img)` | Single image `STRUCT` (`FLOAT64` `[0,1]` or `INT64` `[0,255]`; accepts at most 1 arg) | Toggled `STRUCT<dimensions ARRAY<INT64>, values ARRAY<INT64\|FLOAT64>>` | Switching between `[0, 1)` `FLOAT64` and `[0, 255]` `INT64` pixel scales for imported models |
| **Cloud Vision API Labeling & OCR** | `ML.ANNOTATE_IMAGE` | `CLOUD_AI_VISION_V1` remote model + Object Table | Structured Vision JSON (`labelAnnotations`, `textAnnotations`) | Deterministic label taxonomies, logo/safe-search compliance gates |

## 💥 Break-It & Production Guardrails

| Failure Mode | Anti-Pattern Trigger | Guardrail Catch & Production Fix |
| :--- | :--- | :--- |
| **Passing Raw GCS URI String to `AI.GENERATE` Expecting Image Inspection** | `AI.GENERATE(('Inspect:', 'gs://bucket/img.png'))` | Gemini treats a raw string as plain text rather than fetching image bytes. Pass `OBJ.GET_ACCESS_URL(object_ref, 'r')` (`ObjectRefRuntime`). |
| **Aliasing Object Table `AS ref`** | `FROM demo_vision_pet_images AS ref` | Shadows the built-in `ref` `ObjectRef` column. Always use an explicit alias (`AS pet_images`). |
| **Materializing Unresized 4K Tensors, 3D Array Indexing, or 2-Arg `ML.CONVERT_IMAGE_TYPE`** | `SELECT ML.DECODE_IMAGE(data)` unresized, `img[OFFSET(0)][OFFSET(0)]`, or `ML.CONVERT_IMAGE_TYPE(img, 'INT64')` | BigQuery image functions return `STRUCT<dimensions ARRAY<INT64>, values ARRAY<FLOAT64\|INT64>>` (requiring an Enterprise/Enterprise Plus reservation) and `ML.CONVERT_IMAGE_TYPE(img)` accepts **at most 1 argument**. Chain `ML.RESIZE_IMAGE(..., 64, 64, FALSE)` inline and read `.dimensions[OFFSET(0..2)]` and `ARRAY_LENGTH(.values)`. |
| **2-Argument Multimodal `AI.IF`** | `AI.IF('Shows pet accessory?', OBJ.GET_ACCESS_URL(pet_images.ref, 'r'))` | Blocked by `bq_ai_lab.sql_guard` (`AI_IF_SCORE_SINGLE_STRUCT`). Wrap inside a single tuple: `AI.IF(('Shows pet accessory?', OBJ.GET_ACCESS_URL(pet_images.ref, 'r')))`. |

## 📂 Lesson Files & Execution Runbook

| File | Role |
| :--- | :--- |
| [`demo.ipynb`](./demo.ipynb) | Interactive five-badge notebook running multimodal `AI.GENERATE` on damage & product PNGs, SQL tensor transforms (`ML.DECODE_IMAGE` -> `ML.RESIZE_IMAGE` -> `ML.CONVERT_COLOR_SPACE` -> `ML.CONVERT_IMAGE_TYPE`), `ML.ANNOTATE_IMAGE`, and Break-It checks |
| [`demo.sql`](./demo.sql) | End-to-end SQL demo (`demo_vision_pet_images`, `demo_cloud_vision_model`, multimodal `AI.GENERATE` + `AI.IF((...))`, SQL image transforms, `ML.ANNOTATE_IMAGE`) |
| [`demo.py`](./demo.py) | Live-first Python CLI supporting `--print-plan`, `--sql-dry-run`, and guarded live execution |
| [`exercise.sql`](./exercise.sql) | Guided SQL challenge building a joint claim-photo + policy triage query over `insurance_claims_objects` |
| [`exercise.py`](./exercise.py) | Student scaffold raising `NotImplementedError` until multimodal visual triage is implemented |
| [`solution.sql`](./solution.sql) | Complete SQL reference solution (`solution_vision_pet_images` + multimodal `AI.GENERATE` + `ML.RESIZE_IMAGE`) |
| [`solution.py`](./solution.py) | Complete Python reference solution with typed visual triage assertions |

```bash
# 1. Offline rendered SQL and guardrail check
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/02_unstructured_and_multimodal_processing/02.3_multimodal_gemini_and_image_sql_transforms/demo.py \
  --print-plan

# 2. Free live BigQuery dry-run byte estimation
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/02_unstructured_and_multimodal_processing/02.3_multimodal_gemini_and_image_sql_transforms/demo.py \
  --sql-dry-run

# 3. Guarded live execution
workshops/bigquery-ai-ml-bigframes/.venv/bin/python \
  workshops/bigquery-ai-ml-bigframes/02_unstructured_and_multimodal_processing/02.3_multimodal_gemini_and_image_sql_transforms/demo.py
```

### Step-by-Step Walkthrough of `demo.sql` & `demo.py`

1. **Object Table & Cloud Vision Model Setup (`Statements 1–2`):** Creates `demo_vision_pet_images` over `gs://cloud-samples-data/bigquery/tutorials/cymbal-pets/images/*.png` and registers `demo_cloud_vision_model` (`remote_service_type = 'CLOUD_AI_VISION_V1'`) over `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`.
2. **Joint Multimodal Reasoning (`Statement 3`):** Combines relational fields from `insurance_claims_objects` (`claim_id`, `claim_type`, `estimated_repair_usd`, `adjuster_summary`) with `OBJ.GET_ACCESS_URL(object_ref, 'r')` inside a single `AI.GENERATE` call targeting `gemini-3.8-flash` with constrained `output_schema => 'damage_area STRING, severity STRING, matches_reserve BOOL, inspection_note STRING'`.
3. **Multimodal Predicate Filtering (`Statement 4`):** Filters Cymbal Pets images using single-`STRUCT` `AI.IF(('Does this image prominently feature a pet product or animal?', OBJ.GET_ACCESS_URL(pet_images.ref, 'r')))` while avoiding `AS ref` table shadowing.
4. **In-Warehouse SQL Image Tensor Pipeline (`Statement 4`):** Chains `ML.DECODE_IMAGE(data)` -> `ML.RESIZE_IMAGE(..., 64, 64, FALSE)` -> `ML.CONVERT_COLOR_SPACE(..., 'HSV')` -> 1-argument `ML.CONVERT_IMAGE_TYPE(...)` inside a single SQL expression and reads `.dimensions[OFFSET(0..2)]` and `ARRAY_LENGTH(.values)` directly from `STRUCT<dimensions ARRAY<INT64>, values ARRAY<...>>` (with an on-demand fallback note when no Enterprise/Enterprise Plus reservation is attached).
5. **Deterministic Vision API Labeling (`Statement 6`):** Invokes `ML.ANNOTATE_IMAGE(MODEL demo_cloud_vision_model, TABLE demo_vision_pet_images, STRUCT(['LABEL_DETECTION'] AS vision_features))` to compare deterministic Cloud Vision labels and confidence scores against generative Gemini descriptions.

### Production Design & Multimodal Cost Notes

- **Filter Structured Columns Before Image Decoding:** Both multimodal Gemini vision tokens and `ML.DECODE_IMAGE` slot compute scale linearly with input rows; always filter by `mime_type LIKE 'image/%'`, date partitions, or `estimated_repair_usd` thresholds before calling `OBJ.GET_ACCESS_URL` or `ML.DECODE_IMAGE`.
- **Keep Tensor Transforms Composed Inside One Expression:** Wrapping `ML.RESIZE_IMAGE(ML.DECODE_IMAGE(data), 224, 224, FALSE)` inside a single SQL expression prevents BigQuery from serializing intermediate full-resolution 3D `FLOAT64` arrays between stages.
- **Choose Vision API vs. Gemini Deliberately:** Use `ML.ANNOTATE_IMAGE` (`CLOUD_AI_VISION_V1`) for deterministic safe-search flags, logo hits, and fixed label taxonomies; use multimodal `AI.GENERATE` on `gemini-3.8-flash` when decisions require joint reasoning across pixels *and* relational business context.

### Exercise Verification Checklist

Before comparing with `solution.sql` and `solution.py`, verify every requirement:

- [ ] Passes `OBJ.GET_ACCESS_URL(object_ref, 'r')` (never a raw `gs://` string) into multimodal `AI.GENERATE` and single-`STRUCT` `AI.IF((...))`.
- [ ] Declares a strongly typed `output_schema` and reads fields directly from the returned `STRUCT` plus `.status`.
- [ ] Resizes decoded tensors (`ML.RESIZE_IMAGE`) to `224 x 224` immediately after `ML.DECODE_IMAGE(data)` and never aliases Object Tables `AS ref`.
- [ ] Uses `solution_` table/model prefixes and passes `tools/bq_dry_run.py`, `--print-plan`, and `--sql-dry-run`.

## 📚 Official BigQuery Documentation References

| Topic | Official Documentation |
| :--- | :--- |
| Multimodal SQL Tutorial | [Analyze Multimodal Data with SQL Tutorial](https://docs.cloud.google.com/bigquery/docs/multimodal-data-sql-tutorial) |
| `ML.DECODE_IMAGE` Syntax | [`ML.DECODE_IMAGE` Standard SQL Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-decode-image) |
| `ML.RESIZE_IMAGE` Syntax | [`ML.RESIZE_IMAGE` Standard SQL Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-resize-image) |
| `ML.CONVERT_COLOR_SPACE` Syntax | [`ML.CONVERT_COLOR_SPACE` Standard SQL Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-convert-color-space) |
| `ML.CONVERT_IMAGE_TYPE` Syntax | [`ML.CONVERT_IMAGE_TYPE` Standard SQL Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-convert-image-type) |
| `ML.ANNOTATE_IMAGE` Syntax | [`ML.ANNOTATE_IMAGE` Standard SQL Reference](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-annotate-image) |

## License

Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
Licensed under the Apache License, Version 2.0. See the repository [`LICENSE`](../../../../LICENSE) for details.
