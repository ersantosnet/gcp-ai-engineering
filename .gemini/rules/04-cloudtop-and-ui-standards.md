---
description: Cloudtop development environment conventions, VS Code automated port forwarding rules, headless matplotlib plotting, and strict prohibition of browser alert/confirm/prompt dialogs.
trigger: always_on
---

# 04 — Cloudtop Environment & UI/Frontend Standards

## 1. Cloudtop + VS Code Automated Port Forwarding
- The user's primary development environment is a Linux **Cloudtop** accessed via **VS Code Remote SSH** with **automated port forwarding** enabled.
- **Server Binding & Ports:**
  - Always bind local web servers, ADK web UIs (`adk web`), FastAPI/Flask backends, Vite dev servers, and Streamlit apps to `127.0.0.1` or `localhost` on explicit, unprivileged ports (`8000`–`8999`, `5173`, `8501`).
  - Print the full clickable `http://localhost:<port>` URL clearly to stdout so VS Code automatically detects and forwards the port to the user's local browser.
- **Headless CLI Scripts (`matplotlib`):**
  - When running standalone Python CLI scripts (`demo.py`) on Cloudtop, use non-interactive backends (`matplotlib.use("Agg")` or `plt.close()`) so execution never hangs waiting for an X11 display window. Interactive plots belong inside `.ipynb` notebooks or web UIs.

## 2. Strict Prohibition of Browser Native Alerts in Web Apps
- **NEVER use native browser blocking dialogs** (`window.alert()`, `alert()`, `window.confirm()`, `confirm()`, `window.prompt()`, `prompt()`) for user feedback, errors, confirmations, or status messages in any HTML/JS/React/Streamlit frontend.
- Native browser alerts block the main UI thread, cannot be styled, break automated Playwright/browser testing, and degrade UX.
- **Required Alternatives:**
  - Use non-blocking **toast notifications** (e.g., top-right/bottom-right status toasts with auto-dismiss).
  - Use **inline status banners** (`role="status"` / `role="alert"`) embedded directly in the page layout.
  - Use **accessible custom modal dialogs** (`<dialog>` or styled React modal components) for destructive action confirmations.
