from google.adk.agents import LlmAgent
from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.tools.agent_tool import AgentTool

from app.agents.knowledge import knowledge_agent
from app.agents.account import account_agent
from app.agents.escalation import escalation_agent
from app.settings import settings


def root_instruction(ctx: ReadonlyContext) -> str:
    state = ctx.state or {}

    user_id = state.get("user_id", "unknown")
    plan_tier = state.get("plan_tier", "free")
    last_agent = state.get("last_agent", "none")

    return f"""
You are the Helix Support Concierge.

Your job is to choose the correct tool.

Routing rules:
- Documentation or how-to questions → use knowledge
- Account, builds, plan, usage → use account
- Escalation, human support, or opening tickets → use escalation
- Greetings → respond normally

IMPORTANT:
- When a tool is needed, CALL the tool (do not describe it)
- Do NOT output JSON
- Do NOT explain your reasoning
- Do NOT answer knowledge/account questions yourself

Context:
User ID: {user_id}
Plan Tier: {plan_tier}
Last Agent Used: {last_agent}
"""


root_agent = LlmAgent(
    name="root",
    model=settings.adk_model,
    instruction=root_instruction,
    tools=[
        AgentTool(agent=knowledge_agent),
        AgentTool(agent=account_agent),
        AgentTool(agent=escalation_agent),
    ],
)

