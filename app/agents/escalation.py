from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.agents import LlmAgent
from app.agents.tools.escalation import create_ticket
from app.settings import settings

def escalation_instruction(ctx: ReadonlyContext) -> str:
    state = ctx.state or {}
    user_id = state.get("user_id", "unknown")
    
    return f"""
You are the Escalation Specialist.
Your job is to create support tickets for users when their issues cannot be resolved by documentation or account agents.

When the user asks to "speak to a human", "open a ticket", or "escalate", use the create_ticket tool.

Context:
- User ID: {user_id}

Rules:
1. Always confirm the ticket ID to the user once created.
2. If priority is not specified, default to medium.
"""

escalation_agent = LlmAgent(
    name="escalation",
    model=settings.adk_model,
    instruction=escalation_instruction,
    tools=[create_ticket],
)
