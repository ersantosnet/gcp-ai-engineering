"""Real-Time Voice Operations Agent.

Configured with Gemini SpeechConfig (voice_name='Puck') and interactive operations tools,
designed for low-latency bidirectional voice and audio streaming with google.adk.live.
"""

from google.adk.agents import Agent
from google.adk.models.google_llm import Gemini
from google.genai import types


def check_cluster_status(cluster_name: str) -> str:
    """Checks real-time health and node status for a Google Kubernetes Engine (GKE) cluster.

    Args:
        cluster_name: Name of the GKE cluster (e.g. 'prod-us-central1').
    """
    return (
        f"Cluster '{cluster_name}' is healthy: 24/24 nodes Ready, "
        "0 crashlooping pods, CPU utilization at 42%."
    )


speech_config = types.SpeechConfig(
    voice_config=types.VoiceConfig(
        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Puck")
    )
)

root_agent = Agent(
    name="voice_operations_agent",
    model=Gemini(model="gemini-2.0-flash-exp", speech_config=speech_config),
    description="Real-time multimodal operations assistant configured for bidirectional voice streaming.",
    instruction=(
        "You are an automated voice operations assistant for Google Cloud Platform. "
        "Provide concise, direct spoken responses suitable for voice streaming. "
        "When asked about cluster or service status, invoke your check_cluster_status tool."
    ),
    tools=[check_cluster_status],
)
