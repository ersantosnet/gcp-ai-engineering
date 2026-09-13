import os
from google.adk.agents import config_agent_utils

# In Google ADK, agents can be created declaratively via YAML manifests without writing Python code.
# The adk web and CLI tools discover root_agent.yaml automatically.
# We also load and export root_agent here for programmatic runners.
config_path = os.path.join(os.path.dirname(__file__), "root_agent.yaml")
root_agent = config_agent_utils.from_config(config_path)
