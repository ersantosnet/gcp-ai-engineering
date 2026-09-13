# Lecture 04: Project Evolution — Scaffold Enhancement & 3-Way Upgrade

In Lecture 04, we explore how `agents-cli` manages the software lifecycle of an agent as it matures from a local prototype into an enterprise cloud service.

---

## 1. The Power of `scaffold enhance`

When starting an agent project, developers usually don't know whether they will ultimately deploy to **Google Cloud Run**, **Vertex AI Agent Runtime**, or **GKE**. They also don't want to maintain heavy Terraform infrastructure while still experimenting with prompts.

With `agents-cli`, you don't have to rewrite or restructure your project to move to the cloud:
```bash
# Enhance in-place with Cloud Run deployment configurations
agents-cli scaffold enhance . --deployment-target cloud_run

# Enhance with GitHub Actions CI/CD automation
agents-cli scaffold enhance . --cicd-runner github_actions
```

### What `scaffold enhance` Injects:
* **Production Dockerfile**: Tuned for high concurrency and secure container execution.
* **Terraform IaC**: Modular infrastructure manifests (`deployment/terraform/`) provisioning service accounts, IAM bindings, and storage buckets.
* **CI/CD Workflows**: Automated pipeline scripts (`.github/workflows/` or `cloudbuild.yaml`) running `agents-cli lint`, `agents-cli eval run`, and `agents-cli deploy` on pull requests.
* **`app/fast_api_app.py`**: Wraps the ADK agent into a production-ready FastAPI application with `/health` and `/ready` probes.

Crucially, **your agent logic in `app/agent.py` is untouched**.

---

## 2. Maintaining Codebases with `scaffold upgrade`

AI agent frameworks evolve rapidly. New versions of ADK and `agents-cli` introduce new telemetry integrations, security patches, and SDK capabilities.

Traditionally, upgrading boilerplate code requires manually inspecting Git diffs or re-scaffolding into a separate folder.

`agents-cli scaffold upgrade` solves this with an **intelligent 3-way AST merge**:
```bash
# Preview changes that would be applied
agents-cli scaffold upgrade --dry-run

# Apply upgrades while safely preserving your customized agent code
agents-cli scaffold upgrade --auto-approve
```

### How the 3-Way Merge Works:
1. **Base Version**: The original template version when your project was scaffolded.
2. **Current Project**: Your customized files (including your business tools and prompts).
3. **Target Version**: The newest release of the `agents-cli` template.
4. **Merge Engine**: Merges new scaffolding features into infrastructure files while guaranteeing your custom Python functions in `app/agent.py` are preserved.
