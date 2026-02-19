"""
client/interactive_chat.py
==========================
A terminal-based interactive chat client for the A2A Conversation skill.

Run this script while the server is running to have a live multi-turn
conversation with the agent directly from your terminal.

Usage
-----
    python client/interactive_chat.py
    # or with a custom server URL:
    A2A_BASE_URL=http://localhost:8000 python client/interactive_chat.py

Commands
--------
    /card     — Print the remote agent's AgentCard
    /skills   — List available skills
    /history  — Show conversation history
    /clear    — Start a new conversation (fresh session)
    /quit     — Exit
"""

from __future__ import annotations

import asyncio
import json
import os
import sys

# Allow running from the project root without installing the package
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from client.client import A2AClient, A2AClientError
from a2a.utils import new_conversation_id

BASE_URL = os.getenv("A2A_BASE_URL", "http://localhost:8000")

BANNER = """
╔═══════════════════════════════════════════════════════╗
║          A2A Protocol — Interactive Chat              ║
║  Commands: /card /skills /history /clear /quit        ║
╚═══════════════════════════════════════════════════════╝
"""


async def run_chat(client: A2AClient) -> None:
    conversation_id = new_conversation_id()
    history: list[dict[str, str]] = []

    print(BANNER)
    print(f"  Session ID : {conversation_id}")
    print(f"  Server     : {BASE_URL}")
    print(f"  Skill      : conversation\n")

    while True:
        try:
            user_input = input("You > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not user_input:
            continue

        # ---- Built-in slash commands ---- #
        if user_input.lower() == "/quit":
            print("Goodbye!")
            break

        if user_input.lower() == "/card":
            card = await client.get_agent_card()
            print(json.dumps(card, indent=2))
            continue

        if user_input.lower() == "/skills":
            skills = await client.list_skills()
            for sk in skills:
                streaming = "✓" if sk.get("streaming_supported") else "✗"
                print(f"  [{streaming}] {sk['skill_id']:20s} — {sk['description']}")
            continue

        if user_input.lower() == "/history":
            if not history:
                print("  (no history yet)")
            else:
                for turn in history:
                    role = "You  " if turn["role"] == "user" else "Agent"
                    print(f"  {role} > {turn['content']}")
            continue

        if user_input.lower() == "/clear":
            conversation_id = new_conversation_id()
            history.clear()
            print(f"  New session started: {conversation_id}")
            continue

        # ---- Send message to agent ---- #
        try:
            response = await client.execute(
                "conversation",
                {"message": user_input, "history": history},
                conversation_id=conversation_id,
            )
        except A2AClientError as exc:
            print(f"  [ERROR] {exc}")
            continue

        # Extract reply from response envelope
        reply = (
            response.get("result", {})
            .get("result", {})
            .get("reply", "[no reply]")
        )

        print(f"Agent > {reply}\n")

        # Maintain local history mirror for /history command
        history.append({"role": "user", "content": user_input})
        history.append({"role": "assistant", "content": reply})


async def main() -> None:
    async with A2AClient(BASE_URL) as client:
        # Quick connectivity check
        try:
            card = await client.get_agent_card()
            print(f"\n  Connected to: {card.get('name', 'Unknown Agent')}")
        except Exception as exc:
            print(f"\n  [ERROR] Cannot reach server at {BASE_URL}: {exc}")
            print("  Make sure the server is running: uvicorn server.app:app --reload\n")
            sys.exit(1)

        await run_chat(client)


if __name__ == "__main__":
    asyncio.run(main())
