/* Model Armor Live Arena Frontend (`arena/static/arena.js`).
 * Security & UI Rules:
 * - Strictly ZERO native blocking browser dialogs (no alert, confirm, or prompt).
 * - Strictly ZERO unsafe DOM sinks (uses createElement, textContent, replaceChildren only).
 * - Sends X-CSRF-Token header on all POST requests.
 */

(function () {
  "use strict";

  let csrfToken = "";
  let galleryItems = [];

  const scenarioSelect = document.getElementById("scenario-select");
  const templateSelect = document.getElementById("template-select");
  const directionSelect = document.getElementById("direction-select");
  const mldCheckbox = document.getElementById("mld-checkbox");
  const payloadInput = document.getElementById("payload-input");
  const verdictBanner = document.getElementById("verdict-banner");
  const sdpBox = document.getElementById("sdp-redacted-box");
  const sdpText = document.getElementById("sdp-redacted-text");
  const verdictTbody = document.getElementById("verdict-tbody");
  const comparisonGrid = document.getElementById("comparison-grid");
  const toastContainer = document.getElementById("toast-container");
  const envSubtitle = document.getElementById("env-subtitle");
  const helpDialog = document.getElementById("help-dialog");

  function showToast(message) {
    const toast = document.createElement("div");
    toast.className = "toast";
    toast.textContent = message;
    toastContainer.appendChild(toast);
    window.setTimeout(function () {
      if (toast.parentNode) {
        toast.parentNode.removeChild(toast);
      }
    }, 3200);
  }

  function renderVerdict(verdict, templateId) {
    const isMatch = verdict.filter_match_state === "MATCH_FOUND";
    verdictBanner.className = isMatch
      ? "verdict-banner verdict-match"
      : "verdict-banner verdict-clean";
    verdictBanner.textContent =
      (isMatch ? "🔴 MATCH_FOUND (Blocked / Flagged)" : "🟢 NO_MATCH_FOUND (Clean)") +
      " | Template: " +
      templateId +
      " | Invocation: " +
      verdict.invocation_result +
      " | Version: " +
      verdict.filter_version;

    if (verdict.deidentified_text) {
      sdpBox.className = "sdp-box";
      sdpText.textContent = verdict.deidentified_text;
    } else {
      sdpBox.className = "sdp-box hidden";
      sdpText.textContent = "";
    }

    const rows = [];
    (verdict.filters || []).forEach(function (f) {
      const tr = document.createElement("tr");
      const tdName = document.createElement("td");
      tdName.textContent = f.filter;
      const tdExec = document.createElement("td");
      tdExec.textContent = f.execution_state;
      const tdMatch = document.createElement("td");
      tdMatch.textContent =
        (f.match_state === "MATCH_FOUND" ? "🔴 " : "🟢 ") + f.match_state;
      const tdDetails = document.createElement("td");
      tdDetails.textContent = f.details;
      tr.appendChild(tdName);
      tr.appendChild(tdExec);
      tr.appendChild(tdMatch);
      tr.appendChild(tdDetails);
      rows.push(tr);
    });
    verdictTbody.replaceChildren.apply(verdictTbody, rows);
  }

  function renderComparison(comparisons) {
    const cards = [];
    (comparisons || []).forEach(function (item) {
      const card = document.createElement("div");
      card.className = "card";
      const h3 = document.createElement("h3");
      h3.textContent = item.template_id;
      const pVerdict = document.createElement("p");
      const v = item.verdict;
      pVerdict.textContent =
        (v.filter_match_state === "MATCH_FOUND" ? "🔴 " : "🟢 ") +
        v.filter_match_state;
      card.appendChild(h3);
      card.appendChild(pVerdict);
      if (v.deidentified_text) {
        const pre = document.createElement("pre");
        pre.textContent = "SDP Redacted: " + v.deidentified_text;
        card.appendChild(pre);
      }
      cards.push(card);
    });
    comparisonGrid.replaceChildren.apply(comparisonGrid, cards);
  }

  async function initArena() {
    try {
      const csrfResp = await fetch("/api/csrf-token");
      const csrfData = await csrfResp.json();
      csrfToken = csrfData.csrf_token || "";

      const galResp = await fetch("/api/gallery");
      const galData = await galResp.json();
      envSubtitle.textContent =
        "Project: " +
        galData.project_id +
        " | Regional Endpoint: " +
        galData.regional_endpoint;

      const tmplOpts = [];
      (galData.templates || []).forEach(function (tid) {
        const opt = document.createElement("option");
        opt.value = tid;
        opt.textContent = tid;
        tmplOpts.push(opt);
      });
      templateSelect.replaceChildren.apply(templateSelect, tmplOpts);

      galleryItems = [];
      const scenOpts = [];
      (galData.attacks || []).forEach(function (atk) {
        galleryItems.push(atk);
        const opt = document.createElement("option");
        opt.value = atk.id;
        opt.textContent = "[RED-TEAM " + atk.id + "] " + atk.category + " (" + atk.expected_filter + ")";
        scenOpts.push(opt);
      });
      (galData.benign || []).forEach(function (ben) {
        galleryItems.push({ id: ben.id, payload: ben.payload, direction: "prompt" });
        const opt = document.createElement("option");
        opt.value = ben.id;
        opt.textContent = "[BENIGN " + ben.id + "] " + ben.category;
        scenOpts.push(opt);
      });
      scenarioSelect.replaceChildren.apply(scenarioSelect, scenOpts);
      if (galleryItems.length > 0) {
        payloadInput.value = galleryItems[0].payload;
      }
    } catch (err) {
      showToast("Failed to load Arena metadata: " + String(err));
    }
  }

  scenarioSelect.addEventListener("change", function () {
    const selectedId = scenarioSelect.value;
    const found = galleryItems.find(function (x) {
      return x.id === selectedId;
    });
    if (found) {
      payloadInput.value = found.payload;
      directionSelect.value = found.direction || "prompt";
      showToast("Loaded scenario " + found.id);
    }
  });

  document.getElementById("btn-sanitize").addEventListener("click", async function () {
    const text = payloadInput.value.trim();
    if (!text) {
      showToast("Please enter or select a non-empty prompt payload.");
      return;
    }
    const resp = await fetch("/api/sanitize", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRF-Token": csrfToken,
      },
      body: JSON.stringify({
        text: text,
        direction: directionSelect.value,
        template_id: templateSelect.value,
        enable_multi_language: mldCheckbox.checked,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      showToast("Sanitize request failed: " + (data.detail || resp.statusText));
      return;
    }
    renderVerdict(data.verdict, data.template_id);
    showToast("Evaluated against " + data.template_id);
  });

  document.getElementById("btn-compare").addEventListener("click", async function () {
    const text = payloadInput.value.trim();
    if (!text) {
      showToast("Please enter or select a prompt payload to compare.");
      return;
    }
    const resp = await fetch("/api/compare-templates", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRF-Token": csrfToken,
      },
      body: JSON.stringify({
        text: text,
        enable_multi_language: mldCheckbox.checked,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      showToast("Template comparison failed: " + (data.detail || resp.statusText));
      return;
    }
    renderComparison(data.comparisons);
    showToast("Compared payload across all 4 workshop templates.");
  });

  document.getElementById("open-help-modal").addEventListener("click", function () {
    if (helpDialog && typeof helpDialog.showModal === "function") {
      helpDialog.showModal();
    }
  });

  document.getElementById("close-help-modal").addEventListener("click", function () {
    if (helpDialog && typeof helpDialog.close === "function") {
      helpDialog.close();
    }
  });

  initArena();
})();
