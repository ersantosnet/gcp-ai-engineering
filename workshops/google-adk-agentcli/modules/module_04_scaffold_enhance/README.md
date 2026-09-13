# Module 04: Project Evolution — Scaffold Enhancement & 3-Way Upgrade

This module demonstrates upgrading a local prototype into an enterprise cloud service using `agents-cli scaffold enhance` and keeping code up-to-date with `agents-cli scaffold upgrade`.

---

## 🎯 Concepts Covered

1. **In-Place Enhancement (`scaffold enhance`)**:
   - Injects production Dockerfile, Terraform configs, and CI/CD pipelines without touching your custom code in `app/agent.py`.
2. **The 3-Way AST Merge (`scaffold upgrade`)**:
   - Automatically merges newer CLI features and framework updates into boilerplate files while protecting your business logic from regressions.
3. **Enterprise CI/CD Automation**:
   - GitHub Actions or Google Cloud Build workflow executing `lint`, `eval run`, and conditional `deploy`.

---

## 🚀 Hands-On Commands

### 1. Enhance an Existing Prototype for Cloud Run
```bash
agents-cli scaffold enhance . --deployment-target cloud_run --cicd-runner github_actions
```

### 2. Preview 3-Way AST Upgrade
```bash
agents-cli scaffold upgrade --dry-run
```

### 3. Verify Enhanced Structure
Run the offline enhancement verification runner:
```bash
uv run python agent_noweb.py
```
