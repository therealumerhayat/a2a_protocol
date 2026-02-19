"""
protocol.py
===========
The A2A protocol envelope — the data contract that wraps every request
and response travelling between agents or between a client and an agent.

Design decisions
----------------
- Requests carry a unique message_id for tracing and idempotency.
- Responses echo that ID so the caller can correlate async replies.
- Both models are strict Pydantic BaseModels for schema validation.
- The A2AProtocol class provides factory/validation helpers that the
  server and client layers import without duplicating logic.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


# ======================================================================= #
# Supporting enums                                                          #
# ======================================================================= #


class ExecutionMode(str, Enum):
    """How the client wants results delivered."""
    SYNC = "sync"          # Complete result returned in one response
    STREAMING = "streaming"  # Progressive chunks via WebSocket


class ResponseStatus(str, Enum):
    """Terminal state of a skill execution."""
    SUCCESS = "success"
    ERROR = "error"
    PARTIAL = "partial"   # Used mid-stream to indicate more chunks follow


# ======================================================================= #
# Protocol envelope models                                                  #
# ======================================================================= #


class A2ARequest(BaseModel):
    """
    Envelope for every incoming A2A request.

    The envelope is skill-agnostic: `payload` carries the skill-specific
    data and is validated by the skill itself, not here.
    """

    # Routing
    skill_id: str = Field(
        ..., description="ID of the target skill on the receiving agent."
    )

    # Payload (skill-specific content)
    payload: dict[str, Any] = Field(
        default_factory=dict,
        description="Skill input data — validated by the skill's own schema.",
    )

    # Execution preferences
    mode: ExecutionMode = Field(
        default=ExecutionMode.SYNC,
        description="Whether the client wants a sync or streamed response.",
    )

    # Multi-turn context
    conversation_id: str | None = Field(
        default=None,
        description=(
            "If provided, history for this conversation ID is prepended to the "
            "payload before execution. Required for multi-turn sessions."
        ),
    )

    # Tracing
    message_id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        description="Unique ID for this request; echoed in the response.",
    )
    timestamp: str = Field(
        default_factory=lambda: datetime.utcnow().isoformat() + "Z",
        description="ISO-8601 timestamp of when the request was created.",
    )

    # Protocol version (allows future negotiation)
    protocol_version: str = Field(default="a2a/1.0")


class A2AResponse(BaseModel):
    """
    Envelope wrapping every A2A skill execution result.
    """

    # Correlation
    message_id: str = Field(..., description="Echoed from the originating request.")
    skill_id: str

    # Result
    status: ResponseStatus = ResponseStatus.SUCCESS
    result: dict[str, Any] | None = None
    error: str | None = Field(
        default=None,
        description="Human-readable error message when status == 'error'.",
    )

    # Tracing
    timestamp: str = Field(
        default_factory=lambda: datetime.utcnow().isoformat() + "Z"
    )
    processing_time_ms: float | None = Field(
        default=None,
        description="Wall-clock milliseconds spent executing the skill.",
    )

    @classmethod
    def ok(
        cls,
        message_id: str,
        skill_id: str,
        result: dict[str, Any],
        processing_time_ms: float | None = None,
    ) -> "A2AResponse":
        """Convenience factory for a successful response."""
        return cls(
            message_id=message_id,
            skill_id=skill_id,
            status=ResponseStatus.SUCCESS,
            result=result,
            processing_time_ms=processing_time_ms,
        )

    @classmethod
    def error(
        cls,
        message_id: str,
        skill_id: str,
        error_message: str,
    ) -> "A2AResponse":
        """Convenience factory for an error response."""
        return cls(
            message_id=message_id,
            skill_id=skill_id,
            status=ResponseStatus.ERROR,
            error=error_message,
        )


# ======================================================================= #
# Protocol helper class                                                     #
# ======================================================================= #


class A2AProtocol:
    """
    Stateless helper that the server and client layers use to construct,
    parse, and validate A2A envelopes.

    No state lives here — it is a pure utility namespace so that the
    envelope logic is never duplicated between server and client code.
    """

    VERSION = "a2a/1.0"

    @staticmethod
    def parse_request(raw: dict[str, Any]) -> A2ARequest:
        """
        Parse and validate a raw dictionary into an A2ARequest.
        Raises pydantic.ValidationError if the envelope is malformed.
        """
        return A2ARequest(**raw)

    @staticmethod
    def build_response(
        request: A2ARequest,
        result: dict[str, Any],
        processing_time_ms: float | None = None,
    ) -> A2AResponse:
        """Wrap an execution result in a properly correlated A2AResponse."""
        return A2AResponse.ok(
            message_id=request.message_id,
            skill_id=request.skill_id,
            result=result,
            processing_time_ms=processing_time_ms,
        )

    @staticmethod
    def build_error(request: A2ARequest, error_message: str) -> A2AResponse:
        """Wrap an error string in a properly correlated A2AResponse."""
        return A2AResponse.error(
            message_id=request.message_id,
            skill_id=request.skill_id,
            error_message=error_message,
        )

    @staticmethod
    def is_streaming(request: A2ARequest) -> bool:
        """True if the request was made in streaming mode."""
        return request.mode == ExecutionMode.STREAMING
