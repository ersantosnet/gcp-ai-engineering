from google.adk import Agent
from google.adk import Workflow

generate_fruit_agent = Agent(
    name="generate_fruit_agent",
    instruction="""Return the name of a random fruit.
      Return only the name, nothing else.""",
)

generate_benefit_agent = Agent(
    name="generate_benefit_agent",
    instruction="""Tell me a health benefit about the specified fruit.""",
)

root_agent = Workflow(
    name="root_agent",
    edges=[("START", generate_fruit_agent, generate_benefit_agent)],
)