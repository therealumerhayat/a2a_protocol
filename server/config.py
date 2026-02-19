"""
server/config.py
================
Centralised configuration for the A2A server.

Values are read from environment variables (with sensible defaults) so
the server can be configured differently across dev/staging/production
without touching source code.
"""

from __future__ import annotations

import os


class ServerConfig:
    """
    Single source of truth for all server-level configuration.
    Reads values from environment variables at import time.
    """

    # ------------------------------------------------------------------ #
    # Network                                                              #
    # ------------------------------------------------------------------ #
    HOST: str = os.getenv("A2A_HOST", "0.0.0.0")
    PORT: int = int(os.getenv("A2A_PORT", "8000"))
    BASE_URL: str = os.getenv("A2A_BASE_URL", f"http://localhost:{PORT}")

    # ------------------------------------------------------------------ #
    # Agent identity                                                       #
    # ------------------------------------------------------------------ #
    AGENT_ID: str = os.getenv("A2A_AGENT_ID", "primary-agent-001")
    AGENT_NAME: str = os.getenv("A2A_AGENT_NAME", "A2A Reference Agent")
    AGENT_DESCRIPTION: str = os.getenv(
        "A2A_AGENT_DESCRIPTION",
        "A fully-featured reference implementation of the A2A protocol.",
    )
    AGENT_VERSION: str = os.getenv("A2A_AGENT_VERSION", "1.0.0")

    # ------------------------------------------------------------------ #
    # Protocol                                                             #
    # ------------------------------------------------------------------ #
    PROTOCOL_VERSION: str = "a2a/1.0"

    # ------------------------------------------------------------------ #
    # Logging                                                              #
    # ------------------------------------------------------------------ #
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()

    # ------------------------------------------------------------------ #
    # CORS                                                                 #
    # ------------------------------------------------------------------ #
    # Comma-separated list of allowed origins, e.g. "http://localhost:3000"
    CORS_ORIGINS: list[str] = [
        o.strip()
        for o in os.getenv("CORS_ORIGINS", "*").split(",")
        if o.strip()
    ]

    # ------------------------------------------------------------------ #
    # Streaming / WebSocket                                                #
    # ------------------------------------------------------------------ #
    # Max seconds the server waits between streaming chunks before timing out.
    STREAM_TIMEOUT_SECONDS: int = int(os.getenv("STREAM_TIMEOUT_SECONDS", "60"))

    # ------------------------------------------------------------------ #
    # Multi-turn                                                           #
    # ------------------------------------------------------------------ #
    # Maximum number of turns retained per session.
    MAX_HISTORY_TURNS: int = int(os.getenv("MAX_HISTORY_TURNS", "50"))


# Expose a module-level instance so importers can do `from server.config import config`
config = ServerConfig()
