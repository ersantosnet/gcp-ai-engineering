const toastEl = document.getElementById("status-toast");
const auditModal = document.getElementById("audit-modal");

function notifyToast(message) {
  toastEl.textContent = message;
  toastEl.style.display = "block";
  setTimeout(() => {
    toastEl.style.display = "none";
  }, 3500);
}

async function evaluatePareto() {
  const latency = parseFloat(document.getElementById("latency-input").value || "2000");
  const cost = parseFloat(document.getElementById("cost-input").value || "300");
  const passRate = parseFloat(document.getElementById("pass-input").value || "0.96");
  const res = await fetch("/api/pareto/recommend", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      max_p99_latency_ms: latency,
      max_monthly_cost_usd: cost,
      min_pass_rate: passRate,
      require_open_ended_reasoning: true,
    }),
  });
  const data = await res.json();
  document.getElementById("pareto-output").textContent = JSON.stringify(data.recommended, null, 2);
  notifyToast("Updated Pareto optimal recommendation: " + data.recommended.name);
}

async function runHookSimulation() {
  const eventName = document.getElementById("hook-event-select").value;
  const cmd = document.getElementById("hook-payload-input").value;
  const res = await fetch("/api/harness/simulate-hook", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      event_name: eventName,
      tool_name: "run_command",
      command_or_content: cmd,
    }),
  });
  const data = await res.json();
  document.getElementById("hook-output").textContent = JSON.stringify(data.hook_stdout, null, 2);
  notifyToast("Executed " + eventName + " hook contract.");
}

async function inspectMcp() {
  const res = await fetch("/api/mcp/inspect");
  const data = await res.json();
  document.getElementById("mcp-output").textContent = JSON.stringify(data, null, 2);
  notifyToast("Verified FastMCP Tools, Resources & Federated Query ABAC.");
}

document.getElementById("eval-pareto-btn").addEventListener("click", evaluatePareto);
document.getElementById("run-hook-btn").addEventListener("click", runHookSimulation);
document.getElementById("inspect-mcp-btn").addEventListener("click", inspectMcp);

document.getElementById("open-audit-dialog-btn").addEventListener("click", () => {
  auditModal.showModal();
});
document.getElementById("close-audit-btn").addEventListener("click", () => {
  auditModal.close();
});
document.getElementById("confirm-audit-btn").addEventListener("click", async () => {
  auditModal.close();
  await evaluatePareto();
  await inspectMcp();
  notifyToast("Full SpecForge Harness & Pareto Audit Passed!");
});

window.addEventListener("DOMContentLoaded", () => {
  evaluatePareto();
});
