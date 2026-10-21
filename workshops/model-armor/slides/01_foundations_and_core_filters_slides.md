---
marp: true
theme: default
paginate: true
---

# 🛡️ Google Cloud Model Armor — Deck 1: Foundations & Core Filters

- Model-agnostic & cloud-agnostic AI runtime security scanner
- Regional REP endpoint (`modelarmor.{location}.rep.googleapis.com`) vs. Global FloorSettings (`modelarmor.googleapis.com`)

---

## Core Filters & Hard Limits

- **Prompt Injection & Jailbreak:** Direct, Indirect (RAG/Tool), Multilingual (`MultiLanguageDetectionMetadata`), `>= 3 words` rule
- **Responsible AI (4 Categories) + CSAM:** `HATE_SPEECH`, `HARASSMENT`, `DANGEROUS`, `SEXUALLY_EXPLICIT`
- **Sensitive Data Protection (SDP):** Basic Inspect vs. Advanced Deidentify (`deidentify_result.data.text`)
- **URIs, Documents, Images & Antivirus:** First `256 URLs`, `69 bytes – 4 MB` documents, `us`/`eu` images, Virus scan

- Reference: [https://docs.cloud.google.com/model-armor/overview](https://docs.cloud.google.com/model-armor/overview)
