"""
streaming.py
============
Async streaming utilities for the A2A protocol.

This module provides:
  - StreamingMixin  : mixin that adds standardised streaming behaviour
                      to any class that implements an async generator
  - token_stream    : standalone async generator that wraps any string
                      and yields it token-by-token with a configurable delay

These utilities are consumed by the WebSocket route and by skill
implementations that wish to produce progressive output.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any, AsyncGenerator


# ======================================================================= #
# low-level generators                                                      #
# ======================================================================= #


async def token_stream(
    text: str,
    *,
    chunk_size: int = 1,
    delay_seconds: float = 0.03,
) -> AsyncGenerator[str, None]:
    """
    Simulate token-level streaming by splitting *text* into chunks of
    *chunk_size* characters and yielding each chunk after a short pause.

    Parameters
    ----------
    text          : The full string to stream.
    chunk_size    : Characters per chunk (1 = character-by-character,
                    4 = word-fragment style, etc.).
    delay_seconds : Simulated per-chunk latency in seconds.

    Yields
    ------
    str — successive chunks of the original text.
    """
    for i in range(0, len(text), chunk_size):
        await asyncio.sleep(delay_seconds)
        yield text[i : i + chunk_size]


async def json_event_stream(
    data_generator: AsyncGenerator[str, None],
    *,
    event_type: str = "chunk",
) -> AsyncGenerator[str, None]:
    """
    Wrap an async string generator in Server-Sent Events (SSE) format.

    Each yielded line looks like:
        data: {"type": "chunk", "content": "..."}\\n\\n

    A terminal "done" event is emitted after the generator is exhausted.

    Parameters
    ----------
    data_generator : Async generator producing raw string chunks.
    event_type     : Value of the "type" field in the JSON envelope.

    Yields
    ------
    str — SSE-formatted lines.
    """
    async for chunk in data_generator:
        payload = json.dumps({"type": event_type, "content": chunk})
        yield f"data: {payload}\n\n"

    # Terminal sentinel
    yield f"data: {json.dumps({'type': 'done'})}\n\n"


# ======================================================================= #
# StreamingMixin                                                            #
# ======================================================================= #


class StreamingMixin:
    """
    Mixin that adds high-level streaming helpers to any class.

    Classes that inherit this mixin gain:
      - stream_text()  : stream an arbitrary string as token chunks
      - stream_result(): stream a result dict by serialising it first

    Typical usage in a skill or executor sub-class:

        class MySkill(AgentSkill, StreamingMixin):
            async def stream(self, payload):
                result_text = await self._compute(payload)
                async for chunk in self.stream_text(result_text):
                    yield chunk
    """

    async def stream_text(
        self,
        text: str,
        chunk_size: int = 1,
        delay_seconds: float = 0.03,
    ) -> AsyncGenerator[str, None]:
        """Yield *text* in small chunks with a simulated delay."""
        async for chunk in token_stream(
            text, chunk_size=chunk_size, delay_seconds=delay_seconds
        ):
            yield chunk

    async def stream_result(
        self,
        result: dict[str, Any],
        chunk_size: int = 4,
        delay_seconds: float = 0.02,
    ) -> AsyncGenerator[str, None]:
        """
        Serialise *result* to a JSON string, then stream it chunk-by-chunk.
        Useful when a skill's output is a structured dict but the channel
        expects a text stream.
        """
        serialised = json.dumps(result, indent=2)
        async for chunk in token_stream(
            serialised, chunk_size=chunk_size, delay_seconds=delay_seconds
        ):
            yield chunk


# ======================================================================= #
# WebSocket message helpers                                                 #
# ======================================================================= #


def build_ws_chunk(content: str, seq: int) -> dict[str, Any]:
    """
    Build a structured WebSocket message for a single streaming chunk.

    Parameters
    ----------
    content : The text chunk payload.
    seq     : Zero-based sequence number within the stream.

    Returns
    -------
    dict — ready to be serialised with json.dumps() and sent over WS.
    """
    return {"type": "chunk", "seq": seq, "content": content}


def build_ws_done(total_chunks: int) -> dict[str, Any]:
    """
    Build the terminal WebSocket message signalling end-of-stream.
    """
    return {"type": "done", "total_chunks": total_chunks}


def build_ws_error(message: str) -> dict[str, Any]:
    """
    Build an error WebSocket message.
    """
    return {"type": "error", "message": message}
