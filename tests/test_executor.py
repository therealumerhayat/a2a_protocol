"""
tests/test_executor.py
======================
Unit tests for AgentExecutor — registration, dispatch, and error handling.
"""

import pytest
from a2a.executor import AgentExecutor, SkillNotFoundError, SkillExecutionError
from a2a.agent_skills import SummarizationSkill, ClassificationSkill, ConversationSkill


@pytest.fixture
def executor() -> AgentExecutor:
    ex = AgentExecutor()
    ex.register(SummarizationSkill())
    ex.register(ClassificationSkill())
    ex.register(ConversationSkill())
    return ex


class TestRegistration:
    def test_register_single_skill(self):
        ex = AgentExecutor()
        ex.register(SummarizationSkill())
        assert "summarization" in [s["skill_id"] for s in ex.list_skills()]

    def test_register_duplicate_raises(self):
        ex = AgentExecutor()
        ex.register(SummarizationSkill())
        with pytest.raises(ValueError, match="already registered"):
            ex.register(SummarizationSkill())

    def test_unregister_skill(self):
        ex = AgentExecutor()
        ex.register(SummarizationSkill())
        ex.unregister("summarization")
        assert ex.list_skills() == []

    def test_unregister_unknown_raises(self):
        ex = AgentExecutor()
        with pytest.raises(SkillNotFoundError):
            ex.unregister("nonexistent")

    def test_list_skills_count(self, executor: AgentExecutor):
        assert len(executor.list_skills()) == 3


class TestExecution:
    @pytest.mark.asyncio
    async def test_summarization_executes(self, executor: AgentExecutor):
        result = await executor.execute(
            "summarization",
            {"text": "This is sentence one. This is sentence two. This is sentence three.", "max_sentences": 2},
        )
        assert result["status"] == "success"
        assert "summary" in result["result"]

    @pytest.mark.asyncio
    async def test_classification_executes(self, executor: AgentExecutor):
        result = await executor.execute(
            "classification",
            {"text": "I love this product!", "candidate_labels": ["positive", "negative"]},
        )
        assert result["status"] == "success"
        assert result["result"]["label"] in ["positive", "negative"]

    @pytest.mark.asyncio
    async def test_conversation_executes(self, executor: AgentExecutor):
        result = await executor.execute(
            "conversation",
            {"message": "Hello!", "history": []},
        )
        assert result["status"] == "success"
        assert isinstance(result["result"]["reply"], str)

    @pytest.mark.asyncio
    async def test_unknown_skill_raises(self, executor: AgentExecutor):
        with pytest.raises(SkillNotFoundError):
            await executor.execute("ghost_skill", {})

    @pytest.mark.asyncio
    async def test_invalid_payload_raises(self, executor: AgentExecutor):
        # SummarizationInput requires 'text' with min_length=10
        with pytest.raises(SkillExecutionError):
            await executor.execute("summarization", {"text": "hi"})


class TestStreaming:
    @pytest.mark.asyncio
    async def test_summarization_streams(self, executor: AgentExecutor):
        chunks = []
        async for chunk in executor.stream(
            "summarization",
            {"text": "First sentence here. Second sentence there. Third sentence done.", "max_sentences": 2},
        ):
            chunks.append(chunk)
        assert len(chunks) > 0
        full_text = "".join(chunks)
        assert len(full_text) > 0

    @pytest.mark.asyncio
    async def test_non_streaming_skill_degrades_gracefully(self, executor: AgentExecutor):
        # ClassificationSkill has streaming_supported=False — should yield one chunk
        chunks = []
        async for chunk in executor.stream(
            "classification",
            {"text": "Good product!", "candidate_labels": ["positive", "negative"]},
        ):
            chunks.append(chunk)
        assert len(chunks) == 1  # single fallback chunk
