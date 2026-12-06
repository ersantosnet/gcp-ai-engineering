# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Lesson 06.3 Reference Solution (LIVE-OPT-IN): Multi-Env Bundle Renderer & Validator."""

from __future__ import annotations

import re
import sys
from collections import deque
from pathlib import Path
from typing import Any

import yaml

LESSON_DIR: Path = Path(__file__).resolve().parent
WORKSHOP_DIR: Path = LESSON_DIR.parent.parent
if str(WORKSHOP_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_DIR))

from lakehouse_lab.cli import run_lesson_cli  # noqa: E402
from lakehouse_lab.config import LakehouseConfig  # noqa: E402

EXEC_TAG = "LIVE-OPT-IN"
ENV_TOKEN_RE: re.Pattern[str] = re.compile(r"\$\{env\.([A-Za-z0-9_]+)\}")


def _resolve_value(val: Any, env_cfg: dict[str, Any]) -> Any:
    if isinstance(val, str):
        def _sub(match: re.Match[str]) -> str:
            key = match.group(1)
            if key not in env_cfg:
                raise KeyError(f"Unresolved pipeline variable: ${{env.{key}}}")
            return str(env_cfg[key])

        return ENV_TOKEN_RE.sub(_sub, val)
    if isinstance(val, list):
        return [_resolve_value(item, env_cfg) for item in val]
    if isinstance(val, dict):
        return {k: _resolve_value(v, env_cfg) for k, v in val.items()}
    return val


def _topo_order(actions: list[dict[str, Any]]) -> list[str]:
    names = [str(a["name"]) for a in actions]
    indegree = {n: 0 for n in names}
    children: dict[str, list[str]] = {n: [] for n in names}
    for act in actions:
        dst = str(act["name"])
        for dep in act.get("dependsOn", []) or []:
            if dep not in indegree:
                raise ValueError(f"Unknown dependency {dep!r} on action {dst!r}")
            children[str(dep)].append(dst)
            indegree[dst] += 1
    q = deque(sorted(n for n, d in indegree.items() if d == 0))
    order: list[str] = []
    while q:
        node = q.popleft()
        order.append(node)
        for nxt in sorted(children[node]):
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                q.append(nxt)
    if len(order) != len(names):
        raise ValueError("Cycle detected in pipeline action graph")
    return order


def render_environment_bundle(pipeline_path: Path, env_name: str) -> dict[str, Any]:
    """Render and validate an isolated Dev/QA/Prod Orchestration Pipelines bundle."""
    spec = yaml.safe_load(pipeline_path.read_text(encoding="utf-8"))
    envs = spec.get("environments", {})
    if env_name not in envs:
        raise ValueError(f"Unknown environment {env_name!r}; expected one of {sorted(envs)}")

    wap_branches = [e["icebergWapBranch"] for e in envs.values()]
    clone_datasets = [e["bqCloneDataset"] for e in envs.values()]
    if len(wap_branches) != len(set(wap_branches)):
        raise ValueError("Each environment must isolate its own icebergWapBranch")
    if len(clone_datasets) != len(set(clone_datasets)):
        raise ValueError("Each environment must isolate its own bqCloneDataset")

    env_cfg = envs[env_name]
    if env_name in {"dev", "qa"} and not str(env_cfg.get("dataformSchemaSuffix", "")).strip():
        raise ValueError(f"Non-prod environment {env_name!r} requires a non-empty dataformSchemaSuffix")
    if env_name == "prod" and str(env_cfg.get("dataformSchemaSuffix", "")) != "":
        raise ValueError("prod environment must use an empty dataformSchemaSuffix")

    order = _topo_order(spec["actions"])
    resolved_actions = _resolve_value(spec["actions"], env_cfg)
    resolved_resources = _resolve_value(spec["resources"], env_cfg)

    return {
        "pipeline_id": spec["pipelineId"],
        "environment": env_name,
        "execution_order": order,
        "wap_branch": env_cfg["icebergWapBranch"],
        "clone_dataset": env_cfg["bqCloneDataset"],
        "schema_suffix": env_cfg["dataformSchemaSuffix"],
        "release_compilation_result": resolved_resources["dataform"]["releaseConfig"]["releaseCompilationResult"],
        "actions": resolved_actions,
    }


def run_solution(cfg: LakehouseConfig) -> int:
    """Render and validate all three Dev/QA/Prod promotion bundles offline."""
    pipeline_path = LESSON_DIR / "pipeline.yaml"
    for env_name in ("dev", "qa", "prod"):
        bundle = render_environment_bundle(pipeline_path, env_name)
        print(
            f"[{env_name.upper():4s}] wap={bundle['wap_branch']} | "
            f"clone={bundle['clone_dataset']} | suffix={bundle['schema_suffix']!r} | "
            f"auto_compile={bundle['release_compilation_result']} | "
            f"steps={len(bundle['execution_order'])}"
        )
    print(f"Verified multi-environment promotion bundles for region={cfg.region}")
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for Lesson 06.3 reference solution."""
    steps = (
        ("Validate Environment Isolation", "Assert distinct icebergWapBranch & bqCloneDataset across dev/qa/prod"),
        ("Render ${env.*} Bundles", "Substitute environment tokens cleanly with zero unresolved variables"),
        ("Verify Hybrid Handoff Order", "dataprocServerless -> bq_clone -> bq_audit -> dbt -> dataformService"),
    )
    return run_lesson_cli(
        lesson_id="06.3-solution",
        title="Orchestration Pipelines Multi-Env Bundle Renderer (Reference Solution)",
        exec_tag=EXEC_TAG,
        steps=steps,
        argv=argv,
        prerequisite_note="Attach a Managed Airflow Gen 2/3 runner environment to deploy generated bundles live.",
        live_runner=run_solution,
    )


if __name__ == "__main__":
    raise SystemExit(main())
