# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0

resource "google_project_service" "cicd_apis" {
  for_each           = local.cicd_required_apis
  project            = var.cicd_runner_project_id
  service            = each.value
  disable_on_destroy = false
}
