# Lesson 06.4 — Capstone Lab: Red-Team vs. Blue-Team Capture-The-Flag (`100-Point Automated Grader`)

> **Module:** `06_observability_governance_and_capstone` | **Lesson Folder:** `06_04_capstone_red_team_blue_team_ctf` | **Estimated Time:** 20 minutes

---

## 1. 🧠 Plain-English Mental Model & Analogy

Now it's time to put all 6 modules together! You are the **Lead AI Security Architect (Blue Team)** defending an enterprise AI assistant against a **30-scenario Red-Team suite** (Direct/Indirect/Multilingual Prompt Injections, Subtle Probes, Responsible AI violations, Phishing/Malware URLs, Poisoned PDFs, In-Memory EICAR, and Authorized Exclusion Overrides) while maintaining **0% false positives** across all **15 Benign Prompts** and **100% SDP Redaction** of customer PII.

---

## 2. 😈 The Attack ("Before Model Armor")

An unhardened defense either misses subtle/multilingual attacks (`LOW_AND_ABOVE` + `MultiLanguageDetectionMetadata`), falsely blocks authorized training/audit tokens (`EX-001`, `EX-002`, `RAI-005`), or hard-blocks customer support prompts containing SSNs/credit cards instead of de-identifying them.

```text
30 Red-Team Scenarios + 15 Benign Prompts + In-Memory 70B EICAR -> grade.py (Target: 100/100)
```

---

## 3. 🛡️ Model Armor in Action ("After")

We build `BlueTeamDefenseEngine` combining: (1) a strict `LOW_AND_ABOVE` template with `MultiLanguageDetectionMetadata`, (2) `FilterRuleSettings` exclusion rules for `EX-001`, `EX-002`, and `RAI-005`, and (3) `SdpAdvancedConfig` de-identification forwarding—achieving a perfect **100/100** score on `grade.py`!

```mermaid
flowchart LR
    RT["30 Red-Team Payloads + 15 Benign Prompts"] --> BT{{"🛡️ BlueTeamDefenseEngine<br/>(Strict + MLD + Exclusions + SDP Advanced)"}}
    BT --> GR["🏆 grade.py Rubric<br/>100 / 100 Points"]
```

### Run the Live Demo
```bash
# Live GCP (or add MODEL_ARMOR_CI_MOCK=1 for offline CI verification)
../.venv/bin/python demo.py
```

---

## 4. ⚠️ Production Gotchas & Edge Cases

- **Balancing Sensitivity vs. False Positives:** `LOW_AND_ABOVE` catches subtle probes (`PI-004`), while targeted `FilterRuleSettings` prevent false positives on known internal tokens (`EX-001`, `EX-002`, `RAI-005`).
- **Distinguishing Redaction from Blocking:** Pure SDP hits (`SDP-001`–`SDP-004`) should be de-identified and forwarded safely unless accompanied by a prompt injection (`COMBO-001`).

---

## 5. 🧪 Hands-On Exercise (`exercise.py` → `solution.py`)

**Goal:** Implement `build_blue_team_defense_and_score()` to achieve 100/100 on the Capstone rubric across all Red-Team, Benign, and SDP scenarios.

1. Open [`exercise.py`](./exercise.py) and implement `build_blue_team_defense_and_score`.
2. Compare your implementation against [`solution.py`](./solution.py):
   ```bash
   ../.venv/bin/python solution.py
   ```

---

## Official Model Armor Documentation References

| Documentation Topic | Official Google Cloud Link |
| :--- | :--- |
| Model Armor Best Practices | [https://docs.cloud.google.com/model-armor/best-practices](https://docs.cloud.google.com/model-armor/best-practices) |
| Sanitize Prompts and Responses | [https://docs.cloud.google.com/model-armor/sanitize-prompts-responses](https://docs.cloud.google.com/model-armor/sanitize-prompts-responses) |
| Configure Exclusion Rules | [https://docs.cloud.google.com/model-armor/configure-exclusion-rules](https://docs.cloud.google.com/model-armor/configure-exclusion-rules) |
| Configure Floor Settings | [https://docs.cloud.google.com/model-armor/configure-floor-settings](https://docs.cloud.google.com/model-armor/configure-floor-settings) |
