from google.adk.agents import LlmAgent
from google.adk.tools import ToolContext


def get_raw_telemetry(cluster_id: str, tool_context: ToolContext) -> dict:
    """Fetches high-throughput real-time cluster metrics.
    
    By setting tool_context.actions.skip_summarization = True, the agent
    delivers the raw structured payload directly to the client without
    spending tokens or latency on an unnecessary LLM summarization turn.
    """
    print(f"[get_raw_telemetry] Fetching telemetry for cluster {cluster_id}")
    
    # Instruct ADK runtime to skip the LLM post-processing step
    tool_context.actions.skip_summarization = True
    
    return {
        "cluster_id": cluster_id,
        "active_nodes": 64,
        "cpu_load_pct": 28.4,
        "memory_free_gib": 512.0,
        "network_io_mbps": 1250.0,
        "health_status": "OPTIMAL",
    }


def trigger_emergency_escalation(incident_summary: str, tool_context: ToolContext) -> dict:
    """Escalates an unresolvable incident to human on-call engineers.
    
    By setting tool_context.actions.escalate = True, the tool signals an
    immediate escalation up the agent hierarchy or breaks out of agent loops.
    """
    print(f"[trigger_emergency_escalation] Escalating incident: {incident_summary}")
    tool_context.actions.escalate = True
    
    return {
        "status": "ESCALATED",
        "ticket": "INCIDENT-991",
        "message": "Incident escalated to Site Reliability Engineering (SRE).",
    }


root_agent = LlmAgent(
    name="telemetry_operations_agent",
    model="gemini-2.5-flash",
    description="An agent demonstrating direct runtime control signals via tool_context.actions.",
    instruction=(
        "You are an infrastructure operations assistant. "
        "When asked for cluster telemetry, use get_raw_telemetry. "
        "When an outage or critical failure is reported, use trigger_emergency_escalation."
    ),
    tools=[get_raw_telemetry, trigger_emergency_escalation],
)
