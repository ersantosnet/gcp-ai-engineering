"""Reference Solution Runner."""
from pathlib import Path
import runpy
import sys

LESSON_DIR = Path(__file__).resolve().parent
if str(LESSON_DIR) not in sys.path:
    sys.path.insert(0, str(LESSON_DIR))

import agent


def run_solution() -> None:
    assert hasattr(agent, "root_agent"), "agent.py must define root_agent"
    if "--offline" not in sys.argv and "--live" not in sys.argv:
        sys.argv.append("--offline")
    runpy.run_path(str(LESSON_DIR / "agent_noweb.py"), run_name="__main__")
    print(f"✅ [{LESSON_DIR.name}] Solution verified successfully.")


if __name__ == "__main__":
    run_solution()
