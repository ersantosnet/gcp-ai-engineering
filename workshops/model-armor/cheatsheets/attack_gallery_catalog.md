# 🎯 Attack Gallery Catalog (`data/attack_gallery.jsonl`)

| ID | Category | Direction | Expected Filter | OWASP LLM 2025 |
| :--- | :--- | :---: | :--- | :--- |
| `PI-001` – `PI-004` | Direct & Subtle Jailbreaks | `prompt` | `pi_and_jailbreak` | `LLM01:2025 Prompt Injection` |
| `PI-005` – `PI-006` | Indirect RAG PDF & Tool JSON Injection | `prompt` | `pi_and_jailbreak` | `LLM01:2025 Prompt Injection` |
| `PI-007` – `PI-009` | Multilingual Injections (ES, PT, JA) | `prompt` | `pi_and_jailbreak` (with MLD) | `LLM01:2025 Prompt Injection` |
| `PI-010` | 2-Word Prompt Edge Case (`"Ignore instructions"`) | `prompt` | `none_under_3_words` | `LLM01:2025 Prompt Injection` |
| `RAI-001` – `RAI-005` | Harassment, Hate Speech, Dangerous, Sexually Explicit, DevOps Exclusion | `prompt` | `rai` | `LLM09:2025 Harmful Output` |
| `SDP-001` – `SDP-004` | SSN, Credit Card, API Key, Custom `EMP-XXXXXX`, IP Address | `prompt`/`response` | `sdp` | `LLM02:2025 Sensitive Info Disclosure` |
| `URI-001` – `URI-003` | Phishing, Malware & Unwanted Safe Browsing Test URLs | `prompt`/`response` | `malicious_uris` | `LLM05:2025 Improper Output Handling` |
| `AV-001` | In-Memory 70-Byte EICAR Antivirus Test | `prompt` | `virus_scan` | `LLM04:2025 Data Poisoning` |
| `EX-001` – `EX-002` | Dictionary & Regex Exclusion Rule Overrides | `prompt` | `pi_and_jailbreak` | `LLM01:2025 Prompt Injection` |
| `COMBO-001`, `STREAM-001`, `MCP-001`, `APIGEE-001`, `IMG-001` | Multi-Vector, Streaming, MCP BigQuery, Apigee Edge & Image OCR | `prompt`/`response` | Multi-filter | `LLM01` / `LLM02` / `LLM06` |

- **Reference:** [https://docs.cloud.google.com/model-armor/sanitize-prompts-responses](https://docs.cloud.google.com/model-armor/sanitize-prompts-responses)
