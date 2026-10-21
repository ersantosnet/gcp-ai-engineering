# Architecture 01 — Regional REP Endpoint vs. Global FloorSetting Control Plane

```mermaid
flowchart TB
    subgraph GlobalControlPlane["Global Control Plane (modelarmor.googleapis.com)"]
        ORG["Organization FloorSetting"] --> FLD["Folder FloorSetting"] --> PRJ["Project FloorSetting"]
    end
    subgraph RegionalDataPlane["Regional Data Plane (modelarmor.us-central1.rep.googleapis.com)"]
        TMPL["Regional Template (ma-ws-baseline)"]
        SAN["sanitizeUserPrompt / sanitizeModelResponse"]
        TMPL --> SAN
    end
    PRJ -.->|"Enforces Minimum Policy"| TMPL
```

- **Key Invariant:** Never send template CRUD or sanitization traffic to `modelarmor.googleapis.com` (`403 PERMISSION_DENIED`).
- **Reference:** [https://docs.cloud.google.com/model-armor/locations](https://docs.cloud.google.com/model-armor/locations)
