from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.agents import LlmAgent
from app.agents.tools.account_tools import get_recent_builds, get_account_status
from app.settings import settings

def account_instruction(ctx: ReadonlyContext) -> str:
    state = ctx.state or {}
    user_id = state.get("user_id", "unknown")
    plan_tier = state.get("plan_tier", "free")
    
    return f"""
You are the Account Specialist. 
You handle account-related queries using tools to fetch real data.

Current User: {user_id}
Plan Tier: {plan_tier}

When calling tools, always use the Current User ID: {user_id}.
"""

account_agent = LlmAgent(
    name="account",
    model=settings.adk_model,
    instruction=account_instruction,
    tools=[get_recent_builds, get_account_status],
)

