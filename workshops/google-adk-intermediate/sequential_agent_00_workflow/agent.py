from google.adk import Agent
from google.adk import Workflow

create_essay_agent = Agent(
    name="create_essay_agent",
    instruction="""Write an essay about the topic given by the user.""",
    output_key="essay_output"
)


review_essay_agent = Agent(
    name="review_essay_agent",
    instruction="""Review the given essay {essay_output} and provide feedback.""",
)

root_agent = Workflow(
    name="root_agent",
    edges=[("START", create_essay_agent, review_essay_agent)],
)