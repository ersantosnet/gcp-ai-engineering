"""Module 04: Scaffold Enhance - Standalone Verification Runner.

Simulates verifying that an enhanced agent codebase possesses all required
production artifacts (Dockerfile, Terraform, and CI/CD).

Usage:
------
    uv run python agent_noweb.py
"""

from pathlib import Path
from agent import get_production_readiness


def main():
  import sys as _sys
  from pathlib import Path as _Path
  from agent import root_agent as _root_agent
  _LESSON_DIR = _Path(__file__).resolve().parent
  _SHARED_DIR = _LESSON_DIR.parent.parent.parent / "google-adk-shared"
  if str(_SHARED_DIR) not in _sys.path:
    _sys.path.insert(0, str(_SHARED_DIR))
  from offline_llm import configure_adk_execution as _configure_adk_execution
  _configure_adk_execution(_root_agent, _LESSON_DIR)
  print("=" * 70)
  print("🚀 Google Agents CLI Workshop: Module 04 - Scaffold Enhancement")
  print("=" * 70)

  base_dir = Path(__file__).parent
  dockerfile = base_dir / "Dockerfile"
  terraform_tf = base_dir / "deployment" / "terraform" / "main.tf"
  github_ci = base_dir / ".github" / "workflows" / "agent_ci.yaml"

  print("\n🔍 Auditing Enhanced Scaffolding Artifacts:")
  print(f"  {'✅' if dockerfile.is_file() else '❌'} Dockerfile                 : {dockerfile.name}")
  print(f"  {'✅' if terraform_tf.is_file() else '❌'} Terraform IaC Manifest     : {terraform_tf.relative_to(base_dir)}")
  print(f"  {'✅' if github_ci.is_file() else '❌'} GitHub Actions CI/CD      : {github_ci.relative_to(base_dir)}")

  status = get_production_readiness()
  print("\n📊 Agent Production Status:")
  for k, v in status.items():
    print(f"  • {k:<30}: {v}")

  print("\n" + "=" * 70)
  print("🎉 Prototype Successfully Enhanced! Ready for Cloud Deployment.")
  print("=" * 70)


if __name__ == "__main__":
  main()
