"use strict";

(function initStudio() {
  const badgeEl = document.getElementById("mode-badge");
  const statusEl = document.getElementById("status-banner");
  const errorEl = document.getElementById("error-banner");
  const resetDialog = document.getElementById("reset-dialog");

  function showStatus(message) {
    errorEl.hidden = true;
    statusEl.textContent = message;
    statusEl.hidden = false;
  }

  function showError(message) {
    statusEl.hidden = true;
    errorEl.textContent = message;
    errorEl.hidden = false;
  }

  function updateBadge(label) {
    const clean = label === "LIVE GCP" ? "LIVE GCP" : "OFFLINE PREVIEW";
    badgeEl.textContent = clean;
    badgeEl.setAttribute("data-mode", clean === "LIVE GCP" ? "live" : "offline");
  }

  function renderJson(targetId, payload) {
    const box = document.getElementById(targetId);
    box.textContent = JSON.stringify(payload, null, 2);
  }

  async function requestJson(url, options) {
    const resp = await fetch(url, options);
    const data = await resp.json();
    if (!resp.ok) {
      const detail = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail || data);
      throw new Error("HTTP " + resp.status + ": " + detail);
    }
    if (data && data.badge) {
      updateBadge(data.badge);
    }
    return data;
  }

  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const idx = btn.getAttribute("data-tab");
      document.querySelectorAll(".tab-btn").forEach((b) => {
        const active = b.getAttribute("data-tab") === idx;
        b.classList.toggle("active", active);
        b.setAttribute("aria-selected", active ? "true" : "false");
      });
      document.querySelectorAll(".tab-panel").forEach((panel) => {
        panel.hidden = panel.id !== "panel-" + idx;
      });
    });
  });

  document.getElementById("form-tab1").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    try {
      const body = {
        query: document.getElementById("t1-query").value,
        output_format: document.getElementById("t1-format").value,
        context_budget: Number(document.getElementById("t1-budget").value),
      };
      const data = await requestJson("/api/tab1/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      renderJson("out-tab1", data);
      showStatus("Catalog search complete (" + data.badge + ").");
    } catch (err) {
      showError(err.message);
    }
  });

  document.getElementById("form-tab2").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    try {
      const body = {
        source_uri: document.getElementById("t2-uri").value,
        context_budget: Number(document.getElementById("t2-budget").value),
      };
      const data = await requestJson("/api/tab2/okf", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      renderJson("out-tab2", data);
      showStatus("Loaded OKF v0.2 bundle (" + data.documents.length + " documents).");
    } catch (err) {
      showError(err.message);
    }
  });

  document.getElementById("btn-tab3").addEventListener("click", async () => {
    try {
      const data = await requestJson("/api/tab3/health-lineage", { method: "GET" });
      renderJson("out-tab3", data);
      showStatus("Loaded Auto DQ scorecards and lineage edges.");
    } catch (err) {
      showError(err.message);
    }
  });

  document.getElementById("btn-tab4").addEventListener("click", async () => {
    try {
      const data = await requestJson("/api/tab4/ablation-finops", { method: "GET" });
      renderJson("out-tab4", data);
      showStatus("Computed paired bootstrap 95% CIs and FinOps estimates.");
    } catch (err) {
      showError(err.message);
    }
  });

  document.getElementById("form-tab5").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    try {
      const body = {
        prompt: document.getElementById("t5-prompt").value,
        target_table: document.getElementById("t5-table").value,
      };
      const data = await requestJson("/api/tab5/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      renderJson("out-tab5", data);
      showStatus("Safety gate verdict: " + (data.allowed ? "ALLOWED" : "BLOCKED (" + data.stage + ")"));
    } catch (err) {
      showError(err.message);
    }
  });

  document.getElementById("open-reset-dialog").addEventListener("click", () => {
    resetDialog.showModal();
  });
  document.getElementById("cancel-reset").addEventListener("click", () => {
    resetDialog.close();
  });
  document.getElementById("confirm-reset").addEventListener("click", () => {
    ["out-tab1", "out-tab2", "out-tab3", "out-tab4", "out-tab5"].forEach((id) => {
      document.getElementById(id).textContent = "Cleared.";
    });
    resetDialog.close();
    showStatus("Cleared Studio output panels.");
  });

  requestJson("/api/config", { method: "GET" })
    .then((cfg) => showStatus("Connected (" + cfg.badge + ") | floor=" + cfg.max_bytes_billed_floor + " B"))
    .catch((err) => showError(err.message));
})();
