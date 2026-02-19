"""
examples/multiturn_demo.py
==========================
Demonstrates multi-turn conversation state management over the A2A protocol.

This script conducts a scripted 4-turn conversation through the HTTP API,
showing how the server retains per-session history and the agent can
reference prior context in each reply.

Prerequisites
-------------
    # In terminal 1 — start the server:
    uvicorn server.app:app --reload

    # In terminal 2 — run this demo:
    python examples/multiturn_demo.py
"""

from __future__ import annotations

import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from client.client import A2AClient
from a2a.utils import new_conversation_id

BASE_URL = os.getenv("A2A_BASE_URL", "http://localhost:8000")

# Scripted conversation — simulates a real dialogue
SCRIPT = [
    "Hello! I'd like to learn about the A2A protocol.",
    "What kinds of skills can an agent expose?",
    "How does streaming work in A2A?",
    "Thanks — can you summarise what we've discussed?",
]


async def run_multiturn(client: A2AClient) -> None:
    conversation_id = new_conversation_id()
    print(f"\n  Conversation ID: {conversation_id}\n")

    for turn_num, message in enumerate(SCRIPT, start=1):
        print(f"  Turn {turn_num}")
        print(f"  You   > {message}")

        response = await client.execute(
            "conversation",
            {"message": message},
            conversation_id=conversation_id,
        )

        reply = (
            response.get("result", {})
            .get("result", {})
            .get("reply", "[no reply returned]")
        )
        turn_count = (
            response.get("result", {})
            .get("result", {})
            .get("turn_count", "?")
        )

        print(f"  Agent > {reply}")
        print(f"          (server turn count: {turn_count})\n")

    # Show session metadata from the server
    sessions_data = await client._get("/conversations")
    for session in sessions_data.get("sessions", []):
        if session["conversation_id"] == conversation_id:
            print(f"  Session summary  : {session}")
            break


async def main() -> None:
    print("==========================================================")
    print("  A2A Protocol — Multi-Turn Conversation Demo")
    print(f"  Server: {BASE_URL}")
    print("==========================================================")

    async with A2AClient(BASE_URL) as client:
        try:
            card = await client.get_agent_card()
            print(f"\n  Connected to: {card['name']} v{card['version']}")
        except Exception as exc:
            print(f"\n  [ERROR] Cannot reach {BASE_URL}: {exc}")
            print("  Start the server first: uvicorn server.app:app --reload")
            sys.exit(1)

        await run_multiturn(client)

    print("  Multi-turn demo complete. ✓")


if __name__ == "__main__":
    asyncio.run(main())
