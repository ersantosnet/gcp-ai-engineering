# Module 02: The Development Inner Loop & Local Validation

This module explores the high-velocity feedback loop for developing, testing, and formatting agents locally using `agents-cli playground`, `run`, and `lint`.

---

## 🎯 Concepts Covered

1. **The Web Playground (`agents-cli playground`)**:
   - Launches a local browser interface at `http://localhost:8080`.
   - Supports **hot reloading**: edit tools or prompts in `agent.py` and test instantly without restarting.
   - Provides split-pane inspection of raw LLM prompts, tool execution arguments, and latency traces.
2. **Terminal Smoke Testing (`agents-cli run`)**:
   - Run one-shot queries directly from your bash shell.
   - Use the `-v` flag to inspect raw streaming JSON events (partial tokens, function calls, function responses).
3. **Code Quality & Linting (`agents-cli lint`)**:
   - Enforces Ruff formatting, type safety (`ty check`), and docstring spell-checking (`codespell`) to prevent LLM tool hallucinations.

---

## 🚀 Hands-On Commands

### 1. Launch the Visual Playground
```bash
agents-cli playground
```
Open `http://localhost:8080` in Chrome to test your agent.

### 2. Run a Terminal Query
```bash
agents-cli run "Calculate tax on $250 for Miami, FL"
```

### 3. Run Verbose Event Stream
```bash
agents-cli run -v "Calculate tax on $250 for Miami, FL"
```

### 4. Format & Lint
```bash
agents-cli lint --fix
```
