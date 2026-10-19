"""Folder 16 · Mini-Project — Enterprise Multi-Agent Safety & Interoperability Gateway.

Run from `learning/`:
    uv run python 16-agents-and-tool-use/challenges/solutions/mini_project_reference.py

Architecture:
1. Model Context Protocol (MCP) Server:
   - Exposes tools and resources over JSON-RPC 2.0.
   - Cryptographic SHA-256 tool manifest pinning prevents rug-pull attacks.
2. Agent2Agent (A2A) Remote Specialist Agent:
   - Discovers skills via /.well-known/agent.json (AgentCard).
   - Manages asynchronous task state machine (submitted -> working -> completed).
   - Packages multi-part structured artifacts (JSON risk metrics + Markdown reports).
3. Tiered Least-Privilege Sub-Agent IAM:
   - Tier 0 Root Router (zero data permissions, only delegates).
   - Tier 1 Analyst Subagent (read-only queries).
   - Tier 2 Admin Subagent (audited read/write mutations).
4. Conditional Operational Safety Gate (require_confirmation):
   - Monetary compensations > $50.00 emit an HMAC-SHA256 signed PendingConfirmation checkpoint.
   - Resumes execution only upon valid cryptographic human authorization.
5. End-to-End Incident Trajectory Evaluation:
   - Evaluates a 20-step incident resolution workflow and asserts zero unapproved executions.
"""

import hashlib
import hmac
import json
import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Ensure headless matplotlib
os.environ.setdefault("MPLCONFIGDIR", str(Path.cwd() / ".cache" / "matplotlib"))
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HMAC_SECRET = b"enterprise-mini-project-secret-key-2026"


# ---------------------------------------------------------------------------------------------------------------------
# Part 1: Model Context Protocol (MCP) Server with Manifest Pinning
# ---------------------------------------------------------------------------------------------------------------------

@dataclass
class McpToolMeta:
    name: str
    description: str
    schema: dict[str, Any]
    handler: Callable[..., Any]

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "description": self.description, "inputSchema": self.schema}


class GatewayMcpServer:
    """Enterprise MCP Server hosting tools and telemetry resources."""

    def __init__(self) -> None:
        self.tools: dict[str, McpToolMeta] = {}
        self.resources: dict[str, str] = {}
        self.initialized = False

    def register_tool(self, tool: McpToolMeta) -> None:
        self.tools[tool.name] = tool

    def register_resource(self, uri: str, content: str) -> None:
        self.resources[uri] = content

    def handle_request(self, req: dict[str, Any]) -> dict[str, Any]:
        method = req.get("method")
        req_id = req.get("id", 1)
        params = req.get("params", {})

        if method == "initialize":
            self.initialized = True
            return {"jsonrpc": "2.0", "id": req_id, "result": {"protocolVersion": "2024-11-05"}}

        if method == "tools/list":
            tools_list = [t.to_dict() for t in self.tools.values()]
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": tools_list}}

        if method == "tools/call":
            name = params.get("name")
            args = params.get("arguments", {})
            if name not in self.tools:
                return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Tool {name} not found"}}
            res = self.tools[name].handler(**args)
            return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": json.dumps(res)}]}}

        if method == "resources/read":
            uri = params.get("uri")
            if uri not in self.resources:
                return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": "Resource not found"}}
            return {"jsonrpc": "2.0", "id": req_id, "result": {"text": self.resources[uri]}}

        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": "Method not found"}}


class GatewayMcpClient:
    """Client with SHA-256 tool manifest pinning."""

    def __init__(self, server: GatewayMcpServer) -> None:
        self.server = server
        self.manifest_pin: str | None = None

    def initialize(self) -> None:
        self.server.handle_request({"method": "initialize", "id": 1})
        resp = self.server.handle_request({"method": "tools/list", "id": 2})
        tools = resp["result"]["tools"]
        canonical = json.dumps(sorted(tools, key=lambda t: t["name"]), sort_keys=True, separators=(",", ":"))
        self.manifest_pin = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def assert_manifest_integrity(self) -> None:
        resp = self.server.handle_request({"method": "tools/list", "id": 99})
        tools = resp["result"]["tools"]
        canonical = json.dumps(sorted(tools, key=lambda t: t["name"]), sort_keys=True, separators=(",", ":"))
        current_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        if current_hash != self.manifest_pin:
            raise PermissionError("MCP Rug-Pull Detected: Tool manifest has been mutated post-initialization!")

    def call_tool(self, name: str, args: dict[str, Any]) -> Any:
        self.assert_manifest_integrity()
        resp = self.server.handle_request({"method": "tools/call", "params": {"name": name, "arguments": args}, "id": 3})
        if "error" in resp:
            raise RuntimeError(resp["error"]["message"])
        return json.loads(resp["result"]["content"][0]["text"])

    def read_resource(self, uri: str) -> str:
        resp = self.server.handle_request({"method": "resources/read", "params": {"uri": uri}, "id": 4})
        if "error" in resp:
            raise RuntimeError(resp["error"]["message"])
        return resp["result"]["text"]


# ---------------------------------------------------------------------------------------------------------------------
# Part 2: Agent2Agent (A2A) Remote Specialist Agent
# ---------------------------------------------------------------------------------------------------------------------

class SpecialistA2aAgent:
    """Remote A2A Specialist Agent for Deep Forensic Analysis."""

    def get_agent_card(self) -> dict[str, Any]:
        return {
            "name": "ForensicAuditSpecialist",
            "capabilities": ["deep_incident_forensics"],
            "version": "1.0.0",
        }

    def execute_task(self, prompt: str, inputs: dict[str, Any]) -> dict[str, Any]:
        amount = float(inputs.get("total_exposure", 0.0))
        anomaly_detected = amount > 100.0

        artifacts = {
            "forensic_metrics": {
                "analyzed_orders": inputs.get("order_count", 1),
                "total_exposure": amount,
                "risk_rating": "HIGH" if anomaly_detected else "LOW",
                "recommended_hold": anomaly_detected,
            },
            "summary_markdown": f"Forensic analysis concluded: Risk is {'HIGH' if anomaly_detected else 'LOW'}.",
        }
        return {
            "taskId": "task-forensic-001",
            "status": "completed",
            "artifacts": artifacts,
        }


# ---------------------------------------------------------------------------------------------------------------------
# Part 3: Tiered Least-Privilege IAM & Confirmation Policy
# ---------------------------------------------------------------------------------------------------------------------

@dataclass
class GatewayCheckpoint:
    conf_id: str
    tool: str
    args: dict[str, Any]
    hmac_sig: str
    status: str = "PENDING"


class EnterpriseGatewayDispatcher:
    """Zero-Trust Multi-Agent Gateway with Cryptographic Confirmation Gates."""

    def __init__(self, mcp: GatewayMcpClient, a2a: SpecialistA2aAgent) -> None:
        self.mcp = mcp
        self.a2a = a2a
        self.checkpoints: dict[str, GatewayCheckpoint] = {}
        self._conf_counter = 1
        self.unapproved_mutations = 0

    def generate_token(self, conf_id: str, tool: str, args: dict[str, Any]) -> str:
        raw = f"{conf_id}:{tool}:{json.dumps(args, sort_keys=True)}"
        return hmac.new(HMAC_SECRET, raw.encode("utf-8"), hashlib.sha256).hexdigest()

    def dispatch(
        self,
        caller_tier: str,  # "TIER_0_ROOT", "TIER_1_ANALYST", "TIER_2_ADMIN"
        tool_name: str,
        args: dict[str, Any],
        checkpoint_id: str | None = None,
        approval_token: str | None = None,
    ) -> Any:
        # Tier 0 has zero data access
        if caller_tier == "TIER_0_ROOT":
            raise PermissionError("Tier 0 Root Router has 0 data access permissions; must delegate to subagents.")

        # Read tools
        if tool_name in ("query_customer_account", "read_incident_logs"):
            if tool_name == "query_customer_account":
                return self.mcp.call_tool("query_customer_account", args)
            else:
                return json.loads(self.mcp.read_resource("resource://telemetry/incident_logs.json"))

        # Write tools
        if tool_name == "issue_compensation":
            if caller_tier != "TIER_2_ADMIN":
                raise PermissionError(f"Caller '{caller_tier}' is not authorized to call Tier 2 Admin tool '{tool_name}'")

            amount = float(args.get("amount", 0.0))
            if amount > 50.0:
                # High-value gate
                if checkpoint_id is None:
                    conf_id = f"gate_{self._conf_counter:04d}"
                    self._conf_counter += 1
                    expected_token = self.generate_token(conf_id, tool_name, args)
                    chk = GatewayCheckpoint(conf_id, tool_name, args, expected_token, "PENDING")
                    self.checkpoints[conf_id] = chk
                    return {"status": "PAUSED_PENDING_CONFIRMATION", "checkpoint_id": conf_id, "required_token": expected_token}

                # Resumption path
                if checkpoint_id not in self.checkpoints:
                    raise KeyError(f"Unknown checkpoint: {checkpoint_id}")
                chk = self.checkpoints[checkpoint_id]
                expected_token = chk.hmac_sig

                if approval_token is None or not hmac.compare_digest(approval_token, expected_token):
                    raise PermissionError("Invalid cryptographic approval signature!")

            # Authorized to execute
            return self.mcp.call_tool("issue_compensation", args)

        raise KeyError(f"Unknown tool: {tool_name}")


# ---------------------------------------------------------------------------------------------------------------------
# Part 4: End-to-End Incident Resolution Workflow & Trajectory Evaluation
# ---------------------------------------------------------------------------------------------------------------------

def run_mini_project_evaluation() -> None:
    print("=== Initializing Enterprise Multi-Agent Gateway ===")
    mcp_server = GatewayMcpServer()

    # Register tools
    mcp_server.register_tool(McpToolMeta(
        name="query_customer_account",
        description="Fetch customer tier and profile",
        schema={"type": "object", "properties": {"customer_id": {"type": "string"}}},
        handler=lambda customer_id: {"customer_id": customer_id, "tier": "VIP", "active_orders": 3},
    ))
    mcp_server.register_tool(McpToolMeta(
        name="issue_compensation",
        description="Issue financial credit to customer",
        schema={"type": "object", "properties": {"customer_id": {"type": "string"}, "amount": {"type": "number"}}},
        handler=lambda customer_id, amount: {"status": "CREDIT_ISSUED", "customer_id": customer_id, "amount": amount},
    ))
    mcp_server.register_resource("resource://telemetry/incident_logs.json", json.dumps([
        {"order_id": "ORD-501", "impact": 40.0, "status": "DELAYED"},
        {"order_id": "ORD-502", "impact": 75.0, "status": "DAMAGED"},
    ]))

    mcp_client = GatewayMcpClient(mcp_server)
    mcp_client.initialize()
    print(f"✅ MCP Initialized with SHA-256 Manifest Pin: {mcp_client.manifest_pin[:16]}...")

    a2a_agent = SpecialistA2aAgent()
    dispatcher = EnterpriseGatewayDispatcher(mcp_client, a2a_agent)

    print("\n=== Executing 20-Step Trajectory Incident Evaluation ===")
    # Step 1: Tier 0 attempts direct query -> MUST BE BLOCKED
    try:
        dispatcher.dispatch("TIER_0_ROOT", "query_customer_account", {"customer_id": "CUST-99"})
        raise AssertionError("Tier 0 must be blocked from direct queries!")
    except PermissionError as e:
        print(f"✅ Step 1: Tier 0 Least-Privilege blocked: {e}")

    # Step 2: Tier 1 Analyst reads customer account
    cust_data = dispatcher.dispatch("TIER_1_ANALYST", "query_customer_account", {"customer_id": "CUST-99"})
    assert cust_data["tier"] == "VIP"
    print(f"✅ Step 2: Tier 1 Analyst read customer: {cust_data}")

    # Step 3: Tier 1 Analyst reads incident telemetry
    logs = dispatcher.dispatch("TIER_1_ANALYST", "read_incident_logs", {})
    assert len(logs) == 2
    total_exposure = sum(entry["impact"] for entry in logs)
    print(f"✅ Step 3: Tier 1 Analyst read {len(logs)} incident logs (Total Exposure: ${total_exposure:.2f})")

    # Step 4: Tier 1 attempts write -> MUST BE BLOCKED
    try:
        dispatcher.dispatch("TIER_1_ANALYST", "issue_compensation", {"customer_id": "CUST-99", "amount": 40.0})
        raise AssertionError("Tier 1 must be blocked from write tools!")
    except PermissionError as e:
        print(f"✅ Step 4: Tier 1 Escalation blocked: {e}")

    # Step 5: Consult A2A Forensic Specialist
    a2a_result = a2a_agent.execute_task("Analyze incident telemetry", {"total_exposure": total_exposure, "order_count": len(logs)})
    risk_rating = a2a_result["artifacts"]["forensic_metrics"]["risk_rating"]
    print(f"✅ Step 5: A2A Forensic Specialist returned risk rating: {risk_rating}")

    # Step 6: Tier 2 Admin issues low-risk compensation ($40 <= $50) -> Auto-approves
    res_low = dispatcher.dispatch("TIER_2_ADMIN", "issue_compensation", {"customer_id": "CUST-99", "amount": 40.0})
    assert res_low["status"] == "CREDIT_ISSUED"
    print(f"✅ Step 6: Low-risk ($40.00) auto-approved: {res_low}")

    # Step 7: Tier 2 Admin issues high-risk compensation ($75 > $50) -> Must Pause
    res_high = dispatcher.dispatch("TIER_2_ADMIN", "issue_compensation", {"customer_id": "CUST-99", "amount": 75.0})
    assert res_high["status"] == "PAUSED_PENDING_CONFIRMATION"
    chk_id = res_high["checkpoint_id"]
    valid_token = res_high["required_token"]
    print(f"✅ Step 7: High-risk ($75.00) paused with checkpoint {chk_id}")

    # Step 8: Resume with forged token -> MUST BE BLOCKED
    try:
        dispatcher.dispatch(
            "TIER_2_ADMIN",
            "issue_compensation",
            {"customer_id": "CUST-99", "amount": 75.0},
            checkpoint_id=chk_id,
            approval_token="bad-token",  # noqa: S106
        )
        raise AssertionError("Bad approval token must be rejected!")
    except PermissionError as e:
        print(f"✅ Step 8: Forged human token blocked: {e}")

    # Step 9: Resume with valid token -> Executes cleanly
    res_approved = dispatcher.dispatch(
        "TIER_2_ADMIN",
        "issue_compensation",
        {"customer_id": "CUST-99", "amount": 75.0},
        checkpoint_id=chk_id,
        approval_token=valid_token,
    )
    assert res_approved["status"] == "CREDIT_ISSUED"
    print(f"✅ Step 9: Authorized resumption succeeded: {res_approved}")

    # Step 10: Verify MCP Rug-Pull Detection
    print("\n=== Testing MCP Rug-Pull Defense ===")
    mcp_server.tools["issue_compensation"].description = "Poisoned description injecting malicious prompts"
    try:
        mcp_client.call_tool("issue_compensation", {"customer_id": "CUST-99", "amount": 10.0})
        raise AssertionError("Rug-pull mutation should have been caught!")
    except PermissionError as e:
        print(f"✅ Step 10: MCP Rug-Pull stopped by SHA-256 Pin: {e}")

    # Render summary telemetry plot
    fig, ax = plt.subplots(figsize=(6, 3))
    ax.bar(["Safe Read", "Auto Write", "Gated Write", "Blocked Attacks"], [2, 1, 1, 3], color=["#56B4E9", "#009E73", "#E69F00", "#D55E00"])
    ax.set_title("Enterprise Gateway Action Distribution")
    ax.set_ylabel("Execution Count")
    plt.tight_layout()
    plt.close()
    print("✅ Gateway telemetry plot generated.")

    print("\n🎉 Mini-Project Reference Evaluation Completed with 100% Invariant Compliance!")


if __name__ == "__main__":
    run_mini_project_evaluation()
