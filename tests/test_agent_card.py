"""
tests/test_agent_card.py
========================
Unit tests for the AgentCard and related models.
"""

import pytest
from a2a.agent_card import AgentCard, AgentMetadata, SkillReference


def make_card(**kwargs) -> AgentCard:
    defaults = dict(
        agent_id="test-agent-001",
        name="Test Agent",
        description="A test agent.",
        version="1.0.0",
    )
    defaults.update(kwargs)
    return AgentCard(**defaults)


class TestAgentCard:
    def test_basic_creation(self):
        card = make_card()
        assert card.agent_id == "test-agent-001"
        assert card.name == "Test Agent"
        assert card.version == "1.0.0"
        assert card.protocol_version == "a2a/1.0"

    def test_default_values(self):
        card = make_card()
        assert card.supports_streaming is True
        assert card.supports_multiturn is True
        assert card.skills == []

    def test_skills_registration(self):
        skill_ref = SkillReference(
            skill_id="summarization",
            name="Text Summarizer",
            description="Summarises text.",
            streaming_supported=True,
        )
        card = make_card(skills=[skill_ref])
        assert len(card.skills) == 1
        assert card.skill_ids() == ["summarization"]

    def test_get_skill_found(self):
        skill_ref = SkillReference(
            skill_id="classification",
            name="Classifier",
            description="Classifies text.",
        )
        card = make_card(skills=[skill_ref])
        found = card.get_skill("classification")
        assert found is not None
        assert found.skill_id == "classification"

    def test_get_skill_not_found(self):
        card = make_card()
        assert card.get_skill("nonexistent") is None

    def test_to_discovery_dict(self):
        card = make_card()
        d = card.to_discovery_dict()
        assert "agent_id" in d
        assert "skill_ids" in d
        assert "supports_streaming" in d
        assert "name" in d

    def test_serialisation_roundtrip(self):
        card = make_card()
        dumped = card.model_dump()
        restored = AgentCard(**dumped)
        assert restored.agent_id == card.agent_id
        assert restored.name == card.name


class TestAgentMetadata:
    def test_default_timestamps(self):
        meta = AgentMetadata()
        assert meta.created_at.endswith("Z")

    def test_tags_and_extra(self):
        meta = AgentMetadata(tags=["a2a", "python"], extra={"org": "acme"})
        assert "a2a" in meta.tags
        assert meta.extra["org"] == "acme"


class TestSkillReference:
    def test_defaults(self):
        ref = SkillReference(
            skill_id="x",
            name="X Skill",
            description="Does X.",
        )
        assert ref.streaming_supported is False
        assert "text/plain" in ref.input_content_types
        assert "application/json" in ref.output_content_types
