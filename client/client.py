"""
client/client.py
================
Async A2A client — the programmatic interface for calling an A2A agent.

Features
--------
  - Discover agent capabilities via /agent-card
  - Execute skills in one-shot mode via POST /execute
  - Stream responses via WebSocket /ws/stream
  - Automatic conversation_id management for multi-turn sessions

Usage
-----
    async with A2AClient("http://localhost:8000") as client:
        result = await client.execute("summarization", {"text": "..."})
        print(result)
"""

from __future__ import annotations

import json
import logging
from typing import Any, AsyncGenerator

import httpx
import websockets

from a2a.utils import new_message_id

logger = logging.getLogger("a2a.client")


class A2AClientError(Exception):
    """Base exception for all A2A client errors."""


class A2AClient:
    """
    Async HTTP + WebSocket client for communicating with an A2A agent.

    Parameters
    ----------
    base_url : str
        The root URL of the agent server, e.g. "http://localhost:8000".
    timeout  : float
        HTTP request timeout in seconds.
    """

    def __init__(self, base_url: str, timeout: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._http: httpx.AsyncClient | None = None

    # ------------------------------------------------------------------ #
    # Context manager                                                      #
    # ------------------------------------------------------------------ #

    async def __aenter__(self) -> "A2AClient":
        self._http = httpx.AsyncClient(base_url=self.base_url, timeout=self._timeout)
        return self

    async def __aexit__(self, *_: Any) -> None:
        if self._http:
            await self._http.aclose()
            self._http = None

    # ------------------------------------------------------------------ #
    # Discovery                                                            #
    # ------------------------------------------------------------------ #

    async def get_agent_card(self) -> dict[str, Any]:
        """Fetch and return the remote agent's AgentCard as a dict."""
        response = await self._get("/agent-card")
        return response

    async def list_skills(self) -> list[dict[str, Any]]:
        """Return a list of skill descriptors from the remote agent."""
        response = await self._get("/skills")
        return response.get("skills", [])

    # ------------------------------------------------------------------ #
    # One-shot execution                                                   #
    # ------------------------------------------------------------------ #

    async def execute(
        self,
        skill_id: str,
        payload: dict[str, Any],
        *,
        conversation_id: str | None = None,
    ) -> dict[str, Any]:
        """
        Execute a skill and wait for the complete response.

        Parameters
        ----------
        skill_id        : Target skill on the remote agent.
        payload         : Skill input data (validated by the skill's schema).
        conversation_id : Optional session ID for multi-turn context.

        Returns
        -------
        dict — Full A2AResponse envelope.
        """
        body: dict[str, Any] = {
            "skill_id": skill_id,
            "payload": payload,
            "message_id": new_message_id(),
            "mode": "sync",
        }
        if conversation_id:
            body["conversation_id"] = conversation_id

        logger.info("Executing skill '%s' on %s", skill_id, self.base_url)
        return await self._post("/execute", body)

    # ------------------------------------------------------------------ #
    # Streaming                                                            #
    # ------------------------------------------------------------------ #

    async def stream(
        self,
        skill_id: str,
        payload: dict[str, Any],
    ) -> AsyncGenerator[str, None]:
        """
        Stream a skill's response over WebSocket, yielding text chunks.

        Parameters
        ----------
        skill_id : Target skill.
        payload  : Skill input data.

        Yields
        ------
        str — progressive text chunks as they arrive.
        """
        ws_url = self.base_url.replace("http://", "ws://").replace("https://", "wss://")
        ws_url = f"{ws_url}/ws/stream"

        request_body = json.dumps({
            "skill_id": skill_id,
            "payload": payload,
            "message_id": new_message_id(),
            "mode": "streaming",
        })

        logger.info("Opening WebSocket stream for skill '%s'", skill_id)

        async with websockets.connect(ws_url) as ws:
            await ws.send(request_body)
            while True:
                raw = await ws.recv()
                msg = json.loads(raw)

                if msg.get("type") == "chunk":
                    yield msg.get("content", "")
                elif msg.get("type") == "done":
                    logger.info(
                        "Stream complete. Total chunks: %d", msg.get("total_chunks", 0)
                    )
                    break
                elif msg.get("type") == "error":
                    raise A2AClientError(f"Server stream error: {msg.get('message')}")

    # ------------------------------------------------------------------ #
    # HTTP helpers                                                         #
    # ------------------------------------------------------------------ #

    async def _get(self, path: str) -> dict[str, Any]:
        assert self._http is not None, "Use 'async with A2AClient(...)' context manager."
        resp = await self._http.get(path)
        resp.raise_for_status()
        return resp.json()

    async def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        assert self._http is not None
        resp = await self._http.post(path, json=body)
        if resp.status_code >= 400:
            raise A2AClientError(
                f"HTTP {resp.status_code} from {path}: {resp.text}"
            )
        return resp.json()
