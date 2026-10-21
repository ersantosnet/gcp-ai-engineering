# Lesson 03.1 — Hierarchical Floor Settings (`Organization` → `Folder` → `Project` Minimum Baselines)

> **Module:** `03_governance_floor_settings_and_exclusions` | **Lesson Folder:** `03_01_floor_settings_hierarchy` | **Estimated Time:** 20 minutes

---

## 1. 🧠 Plain-English Mental Model & Analogy

If a Template is an individual team's security scanner profile, a **Floor Setting** (`FloorSetting`) is the **corporate building code**. An individual team can make their template *stricter* than the floor setting, but they can never weaken a filter below the Organization, Folder, or Project floor.

---

## 2. 😈 The Attack ("Before Model Armor")

A developer tries to create a permissive template with `pi_and_jailbreak` disabled (`DISABLED`) in a project where the CISO has enforced a Project `FloorSetting` requiring `pi_and_jailbreak = ENABLED`.

```text
FloorSetting(name='projects/{id}/locations/global/floorSetting', enable_floor_setting_enforcement=True)
```

---

## 3. 🛡️ Model Armor in Action ("After")

Using the **global endpoint** (`modelarmor.googleapis.com`), we configure `FloorSetting` with `IntegratedService.AI_PLATFORM` and `IntegratedService.GOOGLE_MCP_SERVER`, and prove that attempting to create a weaker template raises `400 InvalidArgument`.

```mermaid
flowchart TD
    ORG["Organization FloorSetting<br/>(organizations/{org}/locations/global/floorSetting)"] --> FLD["Folder FloorSetting<br/>(folders/{folder}/locations/global/floorSetting)"]
    FLD --> PRJ["Project FloorSetting<br/>(projects/{project}/locations/global/floorSetting)"]
    PRJ --> TMPL["Regional Template<br/>(Must be >= Floor Sensitivity)"]
```

### Run the Live Demo
```bash
# Live GCP (or add MODEL_ARMOR_CI_MOCK=1 for offline CI verification)
../.venv/bin/python demo.py
```

---

## 4. ⚠️ Production Gotchas & Edge Cases

- **Global Endpoint Required for Floor Settings:** Unlike templates, `get_floor_setting` and `update_floor_setting` MUST be called against `modelarmor.googleapis.com` with `locations/global/floorSetting`.
- **Propagation Delay:** In live GCP environments, FloorSetting updates can take up to **5 minutes** to propagate across regions.

---

## 5. 🧪 Hands-On Exercise (`exercise.py` → `solution.py`)

**Goal:** Implement `enforce_and_verify_project_floor_setting()` to enable a Project `FloorSetting` on the global endpoint, verify that a non-compliant template is rejected, and restore the floor setting.

1. Open [`exercise.py`](./exercise.py) and implement `enforce_and_verify_project_floor_setting`.
2. Compare your implementation against [`solution.py`](./solution.py):
   ```bash
   ../.venv/bin/python solution.py
   ```

---

## Official Model Armor Documentation References

| Documentation Topic | Official Google Cloud Link |
| :--- | :--- |
| Configure Floor Settings | [https://docs.cloud.google.com/model-armor/configure-floor-settings](https://docs.cloud.google.com/model-armor/configure-floor-settings) |
| REST Resource: FloorSetting | [https://docs.cloud.google.com/model-armor/reference/rest/v1/FloorSetting](https://docs.cloud.google.com/model-armor/reference/rest/v1/FloorSetting) |
| REST Method: projects.locations.getFloorSetting | [https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations/getFloorSetting](https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations/getFloorSetting) |
| REST Method: projects.locations.updateFloorSetting | [https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations/updateFloorSetting](https://docs.cloud.google.com/model-armor/reference/rest/v1/projects.locations/updateFloorSetting) |
| REST Resource: folders.locations | [https://docs.cloud.google.com/model-armor/reference/rest/v1/folders.locations](https://docs.cloud.google.com/model-armor/reference/rest/v1/folders.locations) |
| REST Method: folders.locations.getFloorSetting | [https://docs.cloud.google.com/model-armor/reference/rest/v1/folders.locations/getFloorSetting](https://docs.cloud.google.com/model-armor/reference/rest/v1/folders.locations/getFloorSetting) |
| REST Method: folders.locations.updateFloorSetting | [https://docs.cloud.google.com/model-armor/reference/rest/v1/folders.locations/updateFloorSetting](https://docs.cloud.google.com/model-armor/reference/rest/v1/folders.locations/updateFloorSetting) |
| REST Resource: organizations.locations | [https://docs.cloud.google.com/model-armor/reference/rest/v1/organizations.locations](https://docs.cloud.google.com/model-armor/reference/rest/v1/organizations.locations) |
| REST Method: organizations.locations.getFloorSetting | [https://docs.cloud.google.com/model-armor/reference/rest/v1/organizations.locations/getFloorSetting](https://docs.cloud.google.com/model-armor/reference/rest/v1/organizations.locations/getFloorSetting) |
| REST Method: organizations.locations.updateFloorSetting | [https://docs.cloud.google.com/model-armor/reference/rest/v1/organizations.locations/updateFloorSetting](https://docs.cloud.google.com/model-armor/reference/rest/v1/organizations.locations/updateFloorSetting) |
