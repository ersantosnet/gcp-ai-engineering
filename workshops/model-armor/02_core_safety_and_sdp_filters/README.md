# Module 02 — Core Safety Filters, SDP Redaction, Documents, Images & Antivirus

| Lesson | Topic | Key APIs & Concepts |
| :--- | :--- | :--- |
| [`02_01_prompt_injection_jailbreak_and_multilang`](./02_01_prompt_injection_jailbreak_and_multilang/README.md) | Prompt Injection, Jailbreak & Multi-Language | `PiAndJailbreakFilterSettings`, `MultiLanguageDetectionMetadata`, `< 3 words` rule |
| [`02_02_responsible_ai_and_csam_filters`](./02_02_responsible_ai_and_csam_filters/README.md) | Responsible AI (4 Categories) & CSAM | `RaiFilterType` (`HATE_SPEECH`, `HARASSMENT`, `DANGEROUS`, `SEXUALLY_EXPLICIT`), CSAM |
| [`02_03_sdp_basic_vs_advanced_deidentify`](./02_03_sdp_basic_vs_advanced_deidentify/README.md) | SDP Basic vs. SDP Advanced De-Identification | `SdpBasicConfig`, `SdpAdvancedConfig`, `deidentify_result.data.text` |
| [`02_04_malicious_uris_documents_images_and_antivirus`](./02_04_malicious_uris_documents_images_and_antivirus/README.md) | Malicious URIs, Multi-Format Docs, Images & EICAR | `MaliciousUriFilterSettings` (`256-URL cap`), `ByteDataItem` (`69B–4MB`), `IMAGE` (`us`/`eu`), `virus_scan` |

## Official Model Armor Documentation References

| Topic | Official Link |
| :--- | :--- |
| Sanitize Prompts and Responses | [https://docs.cloud.google.com/model-armor/sanitize-prompts-responses](https://docs.cloud.google.com/model-armor/sanitize-prompts-responses) |
| MultiLanguageDetectionMetadata | [https://docs.cloud.google.com/model-armor/reference/rest/v1/MultiLanguageDetectionMetadata](https://docs.cloud.google.com/model-armor/reference/rest/v1/MultiLanguageDetectionMetadata) |
| DataItem & ByteDataItem | [https://docs.cloud.google.com/model-armor/reference/rest/v1/DataItem](https://docs.cloud.google.com/model-armor/reference/rest/v1/DataItem) |
| Feature Availability by Region | [https://docs.cloud.google.com/model-armor/feature-availability-by-region](https://docs.cloud.google.com/model-armor/feature-availability-by-region) |
