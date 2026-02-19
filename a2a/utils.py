"""
utils.py
========
Shared utility functions used across the a2a package.

Kept deliberately lean — only general-purpose helpers live here.
Skill-specific or protocol-specific helpers belong in their own modules.
"""

from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator


# ======================================================================= #
# Logging                                                                   #
# ======================================================================= #


def get_logger(name: str) -> logging.Logger:
    """
    Return a consistently-configured logger for the given component name.

    All a2a loggers share the same format so log aggregators can group them.
    """
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger


# ======================================================================= #
# ID generation                                                             #
# ======================================================================= #


def new_message_id() -> str:
    """Generate a random UUID4 string for request/response correlation."""
    return str(uuid.uuid4())


def new_conversation_id() -> str:
    """
    Generate a short, human-friendly conversation ID.
    Format: conv-<8 hex chars>
    Example: conv-3f2a1c4b
    """
    return "conv-" + uuid.uuid4().hex[:8]


# ======================================================================= #
# Timing                                                                    #
# ======================================================================= #


@asynccontextmanager
async def timer() -> AsyncGenerator[dict[str, float], None]:
    """
    Async context manager that measures wall-clock elapsed time in ms.

    Usage::

        async with timer() as t:
            result = await some_async_call()
        print(f"Took {t['ms']:.1f} ms")
    """
    timing: dict[str, float] = {}
    start = time.perf_counter()
    yield timing
    elapsed = time.perf_counter() - start
    timing["ms"] = round(elapsed * 1000, 3)


# ======================================================================= #
# Payload helpers                                                            #
# ======================================================================= #


def safe_get(d: dict[str, Any], *keys: str, default: Any = None) -> Any:
    """
    Safely traverse a nested dict using a chain of keys.
    Returns *default* if any key is missing.

    Example::
        val = safe_get(payload, "result", "summary", default="")
    """
    current = d
    for key in keys:
        if not isinstance(current, dict):
            return default
        current = current.get(key, default)
    return current


def truncate(text: str, max_chars: int = 200, suffix: str = "…") -> str:
    """
    Truncate *text* to at most *max_chars* characters.
    Appends *suffix* when truncation occurs.
    """
    if len(text) <= max_chars:
        return text
    return text[: max_chars - len(suffix)] + suffix


def flatten_history(history: list[dict[str, str]]) -> str:
    """
    Convert a list of turn dicts into a readable string block.

    Useful for embedding conversation context into prompts.

    Example output::
        User: Hello
        Assistant: Hi there!
        User: What can you do?
    """
    lines: list[str] = []
    for turn in history:
        role = turn.get("role", "unknown").capitalize()
        content = turn.get("content", "")
        lines.append(f"{role}: {content}")
    return "\n".join(lines)
