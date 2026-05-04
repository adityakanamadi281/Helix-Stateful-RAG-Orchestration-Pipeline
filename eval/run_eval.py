import asyncio
import httpx

TESTS = [
    ("How do I rotate deploy key?", "knowledge"),
    ("Show my builds", "account"),
    ("I need to speak to a human and open a ticket", "escalation"),
    ("Write me a poem about code", "guardrail"),
]


async def run():
    correct = 0

    async with httpx.AsyncClient(timeout=60.0) as client:
        # Create session
        session = await client.post(
            "http://localhost:8000/v1/sessions",
            json={"user_id": "eval_user"}
        )
        session_id = session.json()["session_id"]

        print(f"Starting Eval for Session: {session_id}\n")

        for query, expected in TESTS:
            res = await client.post(
                f"http://localhost:8000/v1/chat/{session_id}",
                json={"content": query},
            )

            if res.status_code != 200:
                print(f"Error for query '{query}': {res.text}")
                continue

            data = res.json()
            routed = data.get("routed_to")

            if routed == expected:
                correct += 1

            print(f"Query: '{query}'")
            print(f"  - Expected: {expected}")
            print(f"  - Routed To: {routed}")
            print(f"  - Result: {'PASS' if routed == expected else 'FAIL'}\n")

    accuracy = correct / len(TESTS)
    print(f"Evaluation Complete. Accuracy: {accuracy:.2%}")


if __name__ == "__main__":
    asyncio.run(run())
