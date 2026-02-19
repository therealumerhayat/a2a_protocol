"""
agent_skills.py
===============
Defines the AgentSkill base class and three concrete skill implementations:

  1. SummarizationSkill  — condenses long text into a brief summary
  2. ClassificationSkill — assigns a category label to input text
  3. ConversationSkill   — engages in free-form dialogue

Each skill owns its own input/output Pydantic schemas, validates incoming
data, and returns a strongly typed result. The implementations here are
intentional mock implementations designed to be swapped out for real
ML/LLM calls — the interface contract stays the same.
"""

from __future__ import annotations

import asyncio
import random
from abc import ABC, abstractmethod
from typing import Any, AsyncGenerator

from pydantic import BaseModel, Field, field_validator


# ======================================================================= #
# Input / Output Schemas                                                    #
# ======================================================================= #


class SummarizationInput(BaseModel):
    text: str = Field(..., min_length=10, description="Text to summarise.")
    max_sentences: int = Field(default=3, ge=1, le=10, description="Target sentence count.")


class SummarizationOutput(BaseModel):
    summary: str
    original_word_count: int
    summary_word_count: int
    compression_ratio: float


class ClassificationInput(BaseModel):
    text: str = Field(..., min_length=1, description="Text to classify.")
    candidate_labels: list[str] = Field(
        default_factory=lambda: ["positive", "negative", "neutral"],
        description="Labels to classify into.",
    )

    @field_validator("candidate_labels")
    @classmethod
    def at_least_two_labels(cls, v: list[str]) -> list[str]:
        if len(v) < 2:
            raise ValueError("Provide at least two candidate labels.")
        return v


class ClassificationOutput(BaseModel):
    label: str
    confidence: float
    all_scores: dict[str, float]


class ConversationInput(BaseModel):
    message: str = Field(..., min_length=1, description="User message.")
    history: list[dict[str, str]] = Field(
        default_factory=list,
        description="Prior turns: [{'role': 'user'|'assistant', 'content': '...'}]",
    )


class ConversationOutput(BaseModel):
    reply: str
    turn_count: int


# ======================================================================= #
# Base Skill                                                                #
# ======================================================================= #


class AgentSkill(ABC):
    """
    Abstract base class for all A2A skills.

    Sub-classes must implement:
      - skill_id   : unique string identifier
      - name       : human-readable label
      - description: one-line description
      - execute()  : async method returning a dict
      - stream()   : async generator yielding string chunks
    """

    skill_id: str = ""
    name: str = ""
    description: str = ""
    streaming_supported: bool = False

    @abstractmethod
    async def execute(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Run the skill synchronously (returns full result at once)."""
        ...

    async def stream(self, payload: dict[str, Any]) -> AsyncGenerator[str, None]:
        """
        Stream the result as text chunks.
        Default implementation runs execute() and yields the result as one chunk.
        Skills that support real streaming should override this.
        """
        result = await self.execute(payload)
        yield str(result)

    def describe(self) -> dict[str, Any]:
        """Return a small descriptor dict (used by AgentCard references)."""
        return {
            "skill_id": self.skill_id,
            "name": self.name,
            "description": self.description,
            "streaming_supported": self.streaming_supported,
        }


# ======================================================================= #
# Skill 1: Text Summarization                                               #
# ======================================================================= #


class SummarizationSkill(AgentSkill):
    """
    Condenses a block of text into a concise summary.

    This mock implementation truncates to `max_sentences` sentences.
    Replace the body of _summarize() with a real LLM call in production.
    """

    skill_id = "summarization"
    name = "Text Summarizer"
    description = "Produces a concise summary of the provided text."
    streaming_supported = True

    async def execute(self, payload: dict[str, Any]) -> dict[str, Any]:
        data = SummarizationInput(**payload)
        summary = await self._summarize(data.text, data.max_sentences)
        result = SummarizationOutput(
            summary=summary,
            original_word_count=len(data.text.split()),
            summary_word_count=len(summary.split()),
            compression_ratio=round(
                len(summary.split()) / max(len(data.text.split()), 1), 3
            ),
        )
        return result.model_dump()

    async def stream(self, payload: dict[str, Any]) -> AsyncGenerator[str, None]:
        """Yield the summary word-by-word to simulate token streaming."""
        data = SummarizationInput(**payload)
        summary = await self._summarize(data.text, data.max_sentences)
        for word in summary.split():
            await asyncio.sleep(0.05)  # simulate per-token latency
            yield word + " "

    async def _summarize(self, text: str, max_sentences: int) -> str:
        """
        Mock summarization: split on '.', take the first N sentences,
        and append an ellipsis if truncated.
        """
        await asyncio.sleep(0.1)  # simulate async I/O
        sentences = [s.strip() for s in text.split(".") if s.strip()]
        chosen = sentences[:max_sentences]
        result = ". ".join(chosen)
        if len(sentences) > max_sentences:
            result += "..."
        return result


# ======================================================================= #
# Skill 2: Text Classification                                              #
# ======================================================================= #


class ClassificationSkill(AgentSkill):
    """
    Assigns a label from a candidate set to input text.

    Mock implementation uses a deterministic heuristic based on keyword
    presence. Swap _classify() with a real model inference call.
    """

    skill_id = "classification"
    name = "Text Classifier"
    description = "Classifies text into one of the provided candidate labels."
    streaming_supported = False

    # Simple keyword map for the mock classifier
    _SENTIMENT_HINTS: dict[str, list[str]] = {
        "positive": ["good", "great", "excellent", "love", "happy", "best", "wonderful"],
        "negative": ["bad", "poor", "hate", "terrible", "awful", "worst", "horrible"],
    }

    async def execute(self, payload: dict[str, Any]) -> dict[str, Any]:
        data = ClassificationInput(**payload)
        label, scores = await self._classify(data.text, data.candidate_labels)
        result = ClassificationOutput(
            label=label,
            confidence=scores[label],
            all_scores=scores,
        )
        return result.model_dump()

    async def _classify(
        self, text: str, labels: list[str]
    ) -> tuple[str, dict[str, float]]:
        """Heuristic mock: score labels by keyword hits, fall back to neutral."""
        await asyncio.sleep(0.05)
        text_lower = text.lower()
        raw_scores: dict[str, float] = {}

        for label in labels:
            hints = self._SENTIMENT_HINTS.get(label, [])
            hit_count = sum(1 for h in hints if h in text_lower)
            raw_scores[label] = hit_count + random.uniform(0.01, 0.1)

        total = sum(raw_scores.values())
        scores = {k: round(v / total, 4) for k, v in raw_scores.items()}
        best_label = max(scores, key=lambda k: scores[k])
        return best_label, scores


# ======================================================================= #
# Skill 3: Conversation Responder                                           #
# ======================================================================= #


class ConversationSkill(AgentSkill):
    """
    Generates a contextual reply to a user message, taking prior turns
    into account.

    Mock implementation: produces a canned reply that references the
    conversation history length — replace with an LLM call in production.
    """

    skill_id = "conversation"
    name = "Conversation Responder"
    description = "Engages in multi-turn dialogue with contextual awareness."
    streaming_supported = True

    _RESPONSES: list[str] = [
        "That's an interesting point. Could you elaborate?",
        "I understand. Let me think about that for a moment.",
        "Based on what you've shared, I'd say the key insight is clarity.",
        "Good question! The answer depends on context, but generally speaking…",
        "I've noted what you said earlier. Building on that, I think…",
    ]

    async def execute(self, payload: dict[str, Any]) -> dict[str, Any]:
        data = ConversationInput(**payload)
        reply = await self._generate_reply(data.message, data.history)
        result = ConversationOutput(
            reply=reply,
            turn_count=len(data.history) + 1,
        )
        return result.model_dump()

    async def stream(self, payload: dict[str, Any]) -> AsyncGenerator[str, None]:
        """Yield the reply character-by-character to simulate streaming."""
        data = ConversationInput(**payload)
        reply = await self._generate_reply(data.message, data.history)
        for char in reply:
            await asyncio.sleep(0.02)
            yield char

    async def _generate_reply(self, message: str, history: list[dict]) -> str:
        await asyncio.sleep(0.1)
        base = random.choice(self._RESPONSES)
        if len(history) > 0:
            base = f"(Turn {len(history) + 1}) " + base
        return base
