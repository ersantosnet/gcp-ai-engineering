# Moved: `modules/module_04_scaffold_enhance`

This legacy module folder has expanded into **Module 03: Production Infrastructure, Terraform & Keyless WIF CI/CD** under the modular ADK 2.15 and `agents-cli==1.15.0` layout:

- **Primary Replacement:** [`m03_production_infrastructure/l03_1_scaffold_enhance_and_terraform/`](../../m03_production_infrastructure/l03_1_scaffold_enhance_and_terraform/README.md)
- **Keyless WIF CI/CD:** [`m03_production_infrastructure/l03_2_cicd_with_workload_identity_federation/`](../../m03_production_infrastructure/l03_2_cicd_with_workload_identity_federation/README.md)
- **Module Overview:** [`m03_production_infrastructure/README.md`](../../m03_production_infrastructure/README.md)
- **Workshop Home:** [`README.md`](../../README.md)

The upgraded module enforces safe `cwd=project_dir` execution of `agents-cli scaffold enhance . --dry-run` and `scaffold upgrade --dry-run`, container and `.dockerignore` hygiene (`app.fast_api_app:app`, `/health`, zero secret copy), and keyless GitHub Actions Workload Identity Federation Terraform.

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
