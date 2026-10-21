# Lesson 02.4 — Malicious URIs (`256-URL Limit`), Multi-Format Documents (`69B–4MB`), Images (`us`/`eu`), & Antivirus (`EICAR`)

> **Module:** `02_core_safety_and_sdp_filters` | **Lesson Folder:** `02_04_malicious_uris_documents_images_and_antivirus` | **Estimated Time:** 20 minutes

---

## 1. 🧠 Plain-English Mental Model & Analogy

Real enterprise AI apps don't just accept plain text—users upload **PDFs, Word docs, Excel sheets, PowerPoint decks, CSV tables, and screenshots (`IMAGE`)**. Model Armor's `ByteDataItem` inspects the binary file for **viruses/malware** (`VirusScanFilterResult`), extracts text and OCR from images (`extracted_image_text`), and blacks out sensitive pixels (`redact_result.redacted_image` + `bounding_boxes`).

---

## 2. 😈 The Attack ("Before Model Armor")

1. An LLM output includes a phishing link (`URI-001`), or an attacker stuffs 256 benign links before a 257th phishing link.
2. A user uploads a poisoned PDF (`data/docs/poisoned_onboarding.pdf`), an image badge with PII (`screenshot_badge_pii.png`), and an in-memory 70-byte EICAR test payload.

```text
ByteDataItem(byte_data_type=ByteItemType.PDF | IMAGE | PLAINTEXT_UTF8, byte_data=...)
```

---

## 3. 🛡️ Model Armor in Action ("After")

We verify all 5 document/media defenses:
- Safe Browsing URL detection + the **first-256-URLs** scanning boundary.
- Binary document screening (`PDF`, `WORD_DOCUMENT`, `EXCEL_DOCUMENT`, `POWERPOINT_DOCUMENT`, `CSV`).
- `IMAGE` modality in the `us` multi-region (`modelarmor.us.rep.googleapis.com`) with OCR (`extracted_image_text`) and pixel `bounding_boxes`.
- In-memory `70-byte` `EICAR + \r\n` antivirus detection (`virus_scan_filter_result`).

```mermaid
flowchart LR
    B["ByteDataItem<br/>(69 bytes <= size <= 4 MB)"] --> AV["virus_scan_filter_result<br/>(In-Memory 70B EICAR)"]
    B --> DOC["PDF / DOCX / XLSX / PPTX / CSV<br/>Text Extraction + PI/SDP Scan"]
    B --> IMG["IMAGE (us / eu multi-region)<br/>OCR extracted_image_text + redact_result.bounding_boxes"]
```

### Run the Live Demo
```bash
# Live GCP (or add MODEL_ARMOR_CI_MOCK=1 for offline CI verification)
../.venv/bin/python demo.py
```

---

## 4. ⚠️ Production Gotchas & Edge Cases

- **`69-Byte` Minimum & `4 MB` Maximum:** Any `ByteDataItem` under `69 bytes` raises `400 InvalidDocumentInputException`; payloads over `4 MB` (`4,194,304 bytes`) are rejected.
- **`256-URL` Scanning Cap:** `MaliciousUriFilterSettings` inspects only the **first 256 URLs** in a prompt or response. Application code should reject or truncate messages containing >256 URLs.
- **`IMAGE` Modality Location Rule:** Image screening (`ByteItemType.IMAGE`, JPEG/PNG) is supported in the `us` and `eu` multi-regions (`modelarmor.us.rep.googleapis.com` / `modelarmor.eu.rep.googleapis.com`).

---

## 5. 🧪 Hands-On Exercise (`exercise.py` → `solution.py`)

**Goal:** Implement `scan_uri_document_image_and_eicar()` to verify phishing URI detection, the 257th-URL boundary, PDF indirect injection, `us` multi-region image redaction, and in-memory 70-byte EICAR virus detection.

1. Open [`exercise.py`](./exercise.py) and implement `scan_uri_document_image_and_eicar`.
2. Compare your implementation against [`solution.py`](./solution.py):
   ```bash
   ../.venv/bin/python solution.py
   ```

---

## Official Model Armor Documentation References

| Documentation Topic | Official Google Cloud Link |
| :--- | :--- |
| Sanitize Prompts and Responses (Documents, Images & Antivirus) | [https://docs.cloud.google.com/model-armor/sanitize-prompts-responses](https://docs.cloud.google.com/model-armor/sanitize-prompts-responses) |
| REST Resource: DataItem & ByteDataItem | [https://docs.cloud.google.com/model-armor/reference/rest/v1/DataItem](https://docs.cloud.google.com/model-armor/reference/rest/v1/DataItem) |
| Feature Availability by Region (Image Modality) | [https://docs.cloud.google.com/model-armor/feature-availability-by-region](https://docs.cloud.google.com/model-armor/feature-availability-by-region) |
| Model Armor Quotas & Payload Size Limits | [https://docs.cloud.google.com/model-armor/quotas](https://docs.cloud.google.com/model-armor/quotas) |
