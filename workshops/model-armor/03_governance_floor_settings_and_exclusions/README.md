# Module 03 — Enterprise Governance: Floor Settings, Exclusion Rules, Streaming & FinOps

| Lesson | Topic | Key APIs & Concepts |
| :--- | :--- | :--- |
| [`03_01_floor_settings_hierarchy`](./03_01_floor_settings_hierarchy/README.md) | Hierarchical Floor Settings | `FloorSetting` (`Organization` → `Folder` → `Project`) on `modelarmor.googleapis.com` |
| [`03_02_exclusion_rules_and_false_positives`](./03_02_exclusion_rules_and_false_positives/README.md) | Exclusion Rules (`WordList` & `RegexRule`) | `FilterRuleSettings`, `exclusion_rule_overridden_filters`, 50-rule / 512KB limits |
| [`03_03_filter_version_pinning_and_streaming`](./03_03_filter_version_pinning_and_streaming/README.md) | Filter Version Pinning & Streaming Modes | `FilterVersionSelector` (`STABLE`/`LATEST`), `StreamingMode` (`BUFFERED` vs `REALTIME`) |
| [`03_04_quotas_retry_backoff_and_finops`](./03_04_quotas_retry_backoff_and_finops/README.md) | Quotas, Retry Backoff & Token FinOps | `call_with_backoff`, first 2M tokens free + `$0.10 / 1M` pricing calculator |

## Official Model Armor Documentation References

| Topic | Official Link |
| :--- | :--- |
| Configure Floor Settings | [https://docs.cloud.google.com/model-armor/configure-floor-settings](https://docs.cloud.google.com/model-armor/configure-floor-settings) |
| Configure Exclusion Rules | [https://docs.cloud.google.com/model-armor/configure-exclusion-rules](https://docs.cloud.google.com/model-armor/configure-exclusion-rules) |
| Set Filter Version | [https://docs.cloud.google.com/model-armor/set-filter-version](https://docs.cloud.google.com/model-armor/set-filter-version) |
| Quotas, Retry Strategy & Billing | [https://docs.cloud.google.com/model-armor/quotas](https://docs.cloud.google.com/model-armor/quotas) |
