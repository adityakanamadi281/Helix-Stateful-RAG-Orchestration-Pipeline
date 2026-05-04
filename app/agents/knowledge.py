from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.agents import LlmAgent
from app.agents.tools.search_docs import search_docs
from app.settings import settings

def knowledge_instruction(ctx: ReadonlyContext) -> str:
    state = ctx.state or {}
    plan_tier = state.get("plan_tier", "free")
    
    return f"""
You are the Knowledge Specialist. 
Answer documentation questions using the search_docs tool.

Always cite chunk IDs in your response (e.g., [chunk_123]).

The user is on the {plan_tier} plan.
"""

knowledge_agent = LlmAgent(
    name="knowledge",
    model=settings.adk_model,
    instruction=knowledge_instruction,
    tools=[search_docs],
)


