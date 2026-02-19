"""
examples/streaming_demo.py
==========================
Demonstrates real-time streaming of skill output via WebSocket.

This script connects to a running A2A server and streams the
Summarization and Conversation skills, printing each chunk as it arrives.

Prerequisites
-------------
    # In terminal 1 — start the server:
    uvicorn server.app:app --reload

    # In terminal 2 — run this demo:
    python examples/streaming_demo.py
"""

from __future__ import annotations

import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from client.client import A2AClient

BASE_URL = os.getenv("A2A_BASE_URL", "http://localhost:8000")

LONG_TEXT = (
    "The A2A (Agent-to-Agent) protocol is a structured communication standard "
    "that allows software agents to discover each other, negotiate capabilities, "
    "and exchange messages in a well-defined envelope format. "
    "Unlike traditional REST APIs, A2A carries semantic metadata about the agent "
    "sending and receiving the message. "
    "This makes it possible to build dynamic, self-organising multi-agent systems "
    "where no central registry is required. "
    "Agents publish an AgentCard that advertises their skills, and any peer "
    "can call those skills using a standardised request/response or streaming protocol."
)


async def stream_summarization(client: A2AClient) -> None:
    print("\n── Streaming: Summarization ──────────────────────────────")
    print("Agent > ", end="", flush=True)
    async for chunk in client.stream("summarization", {"text": LONG_TEXT, "max_sentences": 3}):
        print(chunk, end="", flush=True)
    print()  # newline after stream ends


async def stream_conversation(client: A2AClient) -> None:
    print("\n── Streaming: Conversation ───────────────────────────────")
    print("Agent > ", end="", flush=True)
    async for chunk in client.stream(
        "conversation",
        {"message": "Explain why multi-agent systems matter.", "history": []},
    ):
        print(chunk, end="", flush=True)
    print()


async def main() -> None:
    print("==========================================================")
    print("  A2A Protocol — Streaming Demo")
    print(f"  Server: {BASE_URL}")
    print("==========================================================")

    async with A2AClient(BASE_URL) as client:
        # Verify connectivity
        try:
            card = await client.get_agent_card()
            print(f"\n  Connected to: {card['name']} v{card['version']}")
        except Exception as exc:
            print(f"\n  [ERROR] Cannot reach {BASE_URL}: {exc}")
            print("  Start the server first: uvicorn server.app:app --reload")
            sys.exit(1)

        await stream_summarization(client)
        await stream_conversation(client)

    print("\n  Streaming demo complete. ✓")


if __name__ == "__main__":
    asyncio.run(main())
