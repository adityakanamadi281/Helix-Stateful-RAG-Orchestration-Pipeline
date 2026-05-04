import uuid
from app.db.models import Ticket
from app.db.context import get_db_from_context

async def create_ticket(user_id: str, summary: str, priority: str = "medium") -> str:
    """
    Create a support ticket for escalation.
    Returns the ticket ID if successful, or an error message.
    """
    db = get_db_from_context()

    if db is None:
        return "Error: Database session not available."

    ticket_id = f"TICK-{uuid.uuid4().hex[:8].upper()}"

    new_ticket = Ticket(
        ticket_id=ticket_id,
        user_id=user_id,
        summary=summary,
        priority=priority,
    )

    db.add(new_ticket)
    return f"Ticket created successfully. Ticket ID: {ticket_id}"
