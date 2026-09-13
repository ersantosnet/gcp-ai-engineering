"""Diagnostic script to verify local environment readiness for Google Agents CLI & Skills."""

import os
import shutil
import subprocess
from pathlib import Path


def check_binary(name: str) -> tuple[bool, str]:
  """Checks if a command-line binary is present in system PATH."""
  path = shutil.which(name)
  if path:
    return True, path
  return False, "Not found in PATH"


def check_skills_directory() -> tuple[bool, list[str]]:
  """Checks for installed Google Agent Skills in the standard locations."""
  search_dirs = [
      Path.home() / ".agents" / "skills",
      Path.home() / ".gemini" / "config" / "skills",
  ]
  detected_skills = []
  for d in search_dirs:
    if d.is_dir():
      for entry in d.iterdir():
        if entry.is_dir() and entry.name.startswith("google-agents-cli"):
          if entry.name not in detected_skills:
            detected_skills.append(entry.name)
  return len(detected_skills) > 0, detected_skills


def main():
  print("=" * 70)
  print("🔍 Google Agents CLI & Skills Environment Diagnostics")
  print("=" * 70)

  # Check required tools
  tools = ["python3", "uv", "node", "npx", "agents-cli", "gcloud"]
  all_tools_ok = True
  for tool in tools:
    ok, path = check_binary(tool)
    icon = "✅" if ok else "❌"
    print(f"  {icon} {tool:<12}: {path}")
    if not ok and tool in ["python3", "uv", "agents-cli"]:
      all_tools_ok = False

  # Check skills
  skills_ok, skills = check_skills_directory()
  print("\n🧠 Detected Google Agent Skills:")
  if skills:
    for skill in sorted(skills):
      print(f"  ✅ {skill}")
  else:
    print("  ⚠️  No 'google-agents-cli' skills found in ~/.agents/skills/")
    print("     Run: `agents-cli setup` to install them.")

  print("\n" + "=" * 70)
  if all_tools_ok and skills_ok:
    print("🎉 System Ready! You are fully equipped to build agents with skills.")
  else:
    print("ℹ️ Setup required: Run `uv tool install google-agents-cli && agents-cli setup`")
  print("=" * 70)


if __name__ == "__main__":
  main()
