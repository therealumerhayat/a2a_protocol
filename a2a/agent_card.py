"""
agent_card.py
=============
Defines the AgentCard — the identity and capability contract of an A2A agent.

An AgentCard is the first thing an agent publishes. It tells the outside world:
  - Who this agent is
  - What it can do (skills)
  - How to speak to it (input/output schemas)
  - Protocol version it supports

Think of it like a business card that is also an API spec.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class AgentMetadata(BaseModel):
    """Arbitrary key/value metadata attached to an agent or skill."""

    created_at: str = Field(
        default_factory=lambda: datetime.utcnow().isoformat() + "Z",
        description="ISO-8601 creation timestamp (UTC).",
    )
    tags: list[str] = Field(default_factory=list, description="Searchable tags.")
    extra: dict[str, Any] = Field(
        default_factory=dict, description="Extensible metadata bag."
    )


class SkillReference(BaseModel):
    """Lightweight reference to a skill registered on this agent."""

    skill_id: str = Field(..., description="Unique identifier for the skill.")
    name: str = Field(..., description="Human-readable skill name.")
    description: str = Field(..., description="What this skill does.")
    streaming_supported: bool = Field(
        default=False, description="Whether the skill supports streamed output."
    )
    input_content_types: list[str] = Field(
        default_factory=lambda: ["text/plain"],
        description="MIME types accepted as input.",
    )
    output_content_types: list[str] = Field(
        default_factory=lambda: ["application/json"],
        description="MIME types returned as output.",
    )


class AgentCard(BaseModel):
    """
    Complete identity and capability descriptor for an A2A agent.

    Serialised as JSON and published at GET /agent-card so other agents
    and clients can discover this agent's capabilities without any
    out-of-band documentation.
    """

    # Identity
    agent_id: str = Field(..., description="Globally unique agent identifier.")
    name: str = Field(..., description="Display name of the agent.")
    description: str = Field(..., description="What this agent is for.")
    version: str = Field(default="1.0.0", description="SemVer version string.")
    protocol_version: str = Field(
        default="a2a/1.0", description="A2A protocol version supported."
    )

    # Capabilities
    skills: list[SkillReference] = Field(
        default_factory=list,
        description="List of skills this agent exposes.",
    )

    # Communication modes
    supports_streaming: bool = Field(
        default=True,
        description="Agent-level flag: at least one skill supports streaming.",
    )
    supports_multiturn: bool = Field(
        default=True,
        description="Whether the agent maintains conversation state.",
    )

    # Endpoint information — populated by the server layer
    base_url: str = Field(
        default="",
        description="Base URL where this agent is reachable.",
    )

    # Metadata
    metadata: AgentMetadata = Field(default_factory=AgentMetadata)

    # ------------------------------------------------------------------ #
    # Helpers                                                              #
    # ------------------------------------------------------------------ #

    def get_skill(self, skill_id: str) -> SkillReference | None:
        """Return a SkillReference by its ID, or None if not found."""
        for skill in self.skills:
            if skill.skill_id == skill_id:
                return skill
        return None

    def skill_ids(self) -> list[str]:
        """Return a flat list of registered skill IDs."""
        return [s.skill_id for s in self.skills]

    def to_discovery_dict(self) -> dict[str, Any]:
        """
        Compact representation suitable for discovery endpoints.
        Strips deeply nested fields to keep the payload small.
        """
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "description": self.description,
            "version": self.version,
            "protocol_version": self.protocol_version,
            "skill_ids": self.skill_ids(),
            "supports_streaming": self.supports_streaming,
            "supports_multiturn": self.supports_multiturn,
            "base_url": self.base_url,
        }
