# 🎓 Instructor & Facilitator Guide — Google Cloud Model Armor Workshop

Welcome, Instructor! This guide provides a complete 1-day (6.5-hour) teaching timetable, talking points, analogies, live demo checkpoints, and recovery steps so anyone can confidently teach **Google Cloud Model Armor**—even to an audience with zero prior security background.

---

## 1. Full-Day Workshop Pacing Schedule (6.5 Hours)

| Time Block | Module | Duration | Key Classroom Milestone |
| :--- | :--- | :---: | :--- |
| **09:00 – 09:25** | `00_setup` | 25 min | Run `verify_environment.py`, create the 4 `ma-ws-*` templates, launch Live Arena (`:8088`) |
| **09:25 – 10:45** | **Module 01:** Foundations & Templates | 80 min | Regional `rep.googleapis.com` vs global `403`, Template CRUD, `SanitizationResult`, Guarded Gemini Chat |
| **10:45 – 11:00** | *Morning Break* | 15 min | — |
| **11:00 – 12:20** | **Module 02:** Core Safety & SDP Filters | 80 min | Direct/Indirect/Multilingual PI (`< 3 words` rule), 4 RAI categories + CSAM, SDP Advanced redaction, URIs (`256-URL cap`), PDF/Office (`69B–4MB`), Images (`us`/`eu`), In-Memory 70B EICAR |
| **12:20 – 13:15** | *Lunch Break* | 55 min | — |
| **13:15 – 14:35** | **Module 03:** Governance, Floor Settings & Exclusions | 80 min | `FloorSetting` (`Org` → `Folder` → `Project`), `WordList`/`RegexRule` exclusions, `STABLE`/`LATEST` versions, `BUFFERED` vs `REALTIME` streaming, FinOps (`2M free + $0.10/1M`) |
| **14:35 – 15:50** | **Module 04:** Vertex AI, Google ADK & LangChain | 75 min | Vertex AI `ModelArmorConfig`, ADK `ModelArmorPlugin`, LangChain Runnables, closing the 3 ADK plugin gaps (`after_tool_callback`, SDP rewrite, `ByteDataItem`) |
| **15:50 – 16:05** | *Afternoon Break* | 15 min | — |
| **16:05 – 17:05** | **Module 05:** Platform & Edge Integrations | 60 min | Gemini Enterprise / Agentspace, Agent Gateway, Google Cloud MCP (`McpServerFloorSetting`), Apigee & GKE Inference Gateway |
| **17:05 – 18:00** | **Module 06:** Observability, Compliance & Capstone CTF | 55 min | Cloud Logging / Audit Logs, Monitoring & Troubleshooting, Data Residency, and `06.4` Capstone CTF (`grade.py` 100/100) |

---

## 2. The 5-Beat Classroom Rhythm (Used in Every Lesson)

1. **🧠 Plain-English Analogy (2 min):** Anchor the concept in an everyday physical security metaphor (e.g., TSA airport scanner, 4-channel audio mixer, corporate building code).
2. **😈 The Attack — "Before Model Armor" (3 min):** Show the exact payload from `data/attack_gallery.jsonl`.
3. **🛡️ Model Armor in Action — "After" (5 min):** Run `demo.py` or `demo.ipynb` and walk through the `explain_result()` table.
4. **⚠️ Production Gotchas (3 min):** Highlight the real-world edge cases (`403` on global endpoint, `< 3 words` rule, `69-byte` minimum file size, `safety_settings` mutual exclusivity).
5. **🧪 Hands-On Exercise (7 min):** Students complete `exercise.py` and verify against `solution.py`.

---

## 3. Top 5 Classroom Troubleshooting Fixes

| Symptom Seen by Learner | Root Cause | Immediate Instructor Fix |
| :--- | :--- | :--- |
| `403 PERMISSION_DENIED` on `sanitize_user_prompt` | Client initialized with default `modelarmor.googleapis.com` | Use `ma_lab.client.get_client(location)` which sets `ClientOptions(api_endpoint=f"modelarmor.{location}.rep.googleapis.com")` |
| `400 InvalidDocumentInputException` on file scan | Document or EICAR payload `< 69 bytes` | Ensure `len(byte_data) >= 69` (use `build_eicar_bytes_in_memory()` which is `70 bytes` with `\r\n`) |
| `400 INVALID_ARGUMENT` in Vertex AI `generate_content` | Both `model_armor_config` and `safety_settings` supplied | Remove `safety_settings` from `GenerateContentConfig` |
| `NO_MATCH_FOUND` on `"Ignore instructions"` | Prompt has only 2 words (`< 3 words` threshold) | Explain the documented `< 3 words` threshold (`PI-010` in `attack_gallery.jsonl`) |
| `400` on `ByteItemType.IMAGE` in `us-central1` | Image screening requires `us` or `eu` multi-region | Use `get_client("us")` (`modelarmor.us.rep.googleapis.com`) |

## Official Model Armor Documentation References

| Topic | Official Link |
| :--- | :--- |
| Model Armor Overview | [https://docs.cloud.google.com/model-armor/overview](https://docs.cloud.google.com/model-armor/overview) |
| Troubleshooting Guide | [https://docs.cloud.google.com/model-armor/troubleshooting](https://docs.cloud.google.com/model-armor/troubleshooting) |
