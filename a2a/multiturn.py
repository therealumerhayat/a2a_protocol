"""
multiturn.py
============
In-memory multi-turn conversation management for A2A agents.

The ConversationStore keeps a dictionary of ConversationSession objects,
keyed by conversation_id. Each session holds:
  - A list of message turns (role + content)
  - A creation timestamp
  - A last-active timestamp

The store is intentionally in-memory. For production, swap the dict
with a Redis or database backend while keeping the same public API.

Usage
-----
    store = ConversationStore()
    session = store.get_or_create("conv-abc-123")
    session.add_turn("user", "Hello there!")
    history = session.get_history()
    store.clear_session("conv-abc-123")
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


# ======================================================================= #
# Data models                                                               #
# ======================================================================= #


class Turn(BaseModel):
    """A single message turn in a conversation."""

    role: str = Field(..., description="'user' or 'assistant'.")
    content: str = Field(..., description="Text content of the turn.")
    timestamp: str = Field(
        default_factory=lambda: datetime.utcnow().isoformat() + "Z"
    )


class ConversationSession(BaseModel):
    """
    A single conversation session — essentially a named message list
    with metadata tracking how long the session has been alive.
    """

    conversation_id: str
    turns: list[Turn] = Field(default_factory=list)
    created_at: str = Field(
        default_factory=lambda: datetime.utcnow().isoformat() + "Z"
    )
    last_active: str = Field(
        default_factory=lambda: datetime.utcnow().isoformat() + "Z"
    )

    # ------------------------------------------------------------------ #
    # Mutation helpers                                                     #
    # ------------------------------------------------------------------ #

    def add_turn(self, role: str, content: str) -> Turn:
        """Append a new turn and update the last_active timestamp."""
        turn = Turn(role=role, content=content)
        self.turns.append(turn)
        self.last_active = datetime.utcnow().isoformat() + "Z"
        return turn

    def get_history(self) -> list[dict[str, str]]:
        """
        Return conversation history as a plain list of dicts, compatible
        with the ConversationInput.history schema in agent_skills.py.
        """
        return [{"role": t.role, "content": t.content} for t in self.turns]

    def clear(self) -> None:
        """Wipe all turns from this session (keeps the session alive)."""
        self.turns.clear()
        self.last_active = datetime.utcnow().isoformat() + "Z"

    @property
    def turn_count(self) -> int:
        return len(self.turns)

    def last_n_turns(self, n: int) -> list[dict[str, str]]:
        """Return only the most recent *n* turns (useful for context window limits)."""
        return [{"role": t.role, "content": t.content} for t in self.turns[-n:]]

    def summarise(self) -> dict[str, Any]:
        """Lightweight metadata dict — no message content."""
        return {
            "conversation_id": self.conversation_id,
            "turn_count": self.turn_count,
            "created_at": self.created_at,
            "last_active": self.last_active,
        }


# ======================================================================= #
# Session store                                                             #
# ======================================================================= #


class ConversationStore:
    """
    In-memory store for all active conversation sessions.

    Thread-safety note: this implementation is safe for use in a single
    async event loop (no concurrent dict mutations). For multi-process
    deployments, replace the dict with a shared backend such as Redis.
    """

    def __init__(self) -> None:
        self._sessions: dict[str, ConversationSession] = {}

    # ------------------------------------------------------------------ #
    # Session lifecycle                                                    #
    # ------------------------------------------------------------------ #

    def get_or_create(self, conversation_id: str) -> ConversationSession:
        """
        Return an existing session by ID, or create a fresh one if not found.
        This is the primary entry point for all multi-turn interactions.
        """
        if conversation_id not in self._sessions:
            session = ConversationSession(conversation_id=conversation_id)
            self._sessions[conversation_id] = session
        return self._sessions[conversation_id]

    def get(self, conversation_id: str) -> ConversationSession | None:
        """Return session by ID, or None if it does not exist."""
        return self._sessions.get(conversation_id)

    def clear_session(self, conversation_id: str) -> bool:
        """
        Delete a session entirely.
        Returns True if it existed, False otherwise.
        """
        if conversation_id in self._sessions:
            del self._sessions[conversation_id]
            return True
        return False

    def list_sessions(self) -> list[dict[str, Any]]:
        """Return summary metadata for every active session."""
        return [s.summarise() for s in self._sessions.values()]

    @property
    def session_count(self) -> int:
        return len(self._sessions)

    # ------------------------------------------------------------------ #
    # History helpers                                                      #
    # ------------------------------------------------------------------ #

    def get_history(self, conversation_id: str) -> list[dict[str, str]]:
        """
        Convenience: return turn history for a session, or [] if unknown.
        Used by the server route to hydrate a request's history field.
        """
        session = self.get(conversation_id)
        if session is None:
            return []
        return session.get_history()

    def record_exchange(
        self,
        conversation_id: str,
        user_message: str,
        assistant_reply: str,
    ) -> None:
        """
        Add a user turn followed by an assistant turn in one atomic call.
        Creates the session if it does not exist.
        """
        session = self.get_or_create(conversation_id)
        session.add_turn("user", user_message)
        session.add_turn("assistant", assistant_reply)
