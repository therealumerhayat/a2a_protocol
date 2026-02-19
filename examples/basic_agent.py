"""
examples/basic_agent.py
=======================
Demonstrates the simplest possible A2A interaction:
  1. Register skills with an executor
  2. Execute each skill once with a sample payload
  3. Print the structured results

Run from the project root:
    python examples/basic_agent.py
"""

from __future__ import annotations

import asyncio
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from a2a.agent_skills import SummarizationSkill, ClassificationSkill, ConversationSkill
from a2a.executor import AgentExecutor


SAMPLE_TEXT = (
    "Artificial intelligence has transformed nearly every industry. "
    "From healthcare diagnostics to financial forecasting, machine learning "
    "models now assist in decisions that once required exclusively human judgment. "
    "Despite these advances, questions around transparency, bias, and accountability "
    "remain at the forefront of the AI ethics conversation."
)


async def demo_summarization(executor: AgentExecutor) -> None:
    print("\n── Summarization ─────────────────────────────────────────")
    result = await executor.execute(
        "summarization",
        {"text": SAMPLE_TEXT, "max_sentences": 2},
    )
    data = result["result"]
    print(f"  Summary          : {data['summary']}")
    print(f"  Original words   : {data['original_word_count']}")
    print(f"  Summary words    : {data['summary_word_count']}")
    print(f"  Compression ratio: {data['compression_ratio']}")


async def demo_classification(executor: AgentExecutor) -> None:
    print("\n── Classification ────────────────────────────────────────")
    result = await executor.execute(
        "classification",
        {
            "text": "This product is absolutely wonderful and I love it!",
            "candidate_labels": ["positive", "negative", "neutral"],
        },
    )
    data = result["result"]
    print(f"  Predicted label: {data['label']}")
    print(f"  Confidence     : {data['confidence']:.4f}")
    print(f"  All scores     : {data['all_scores']}")


async def demo_conversation(executor: AgentExecutor) -> None:
    print("\n── Conversation ──────────────────────────────────────────")
    result = await executor.execute(
        "conversation",
        {"message": "What can you tell me about agent-to-agent systems?", "history": []},
    )
    data = result["result"]
    print(f"  Reply     : {data['reply']}")
    print(f"  Turn count: {data['turn_count']}")


async def main() -> None:
    executor = AgentExecutor()
    executor.register(SummarizationSkill())
    executor.register(ClassificationSkill())
    executor.register(ConversationSkill())

    print("==========================================================")
    print("  A2A Protocol — Basic Agent Demo")
    print("==========================================================")

    await demo_summarization(executor)
    await demo_classification(executor)
    await demo_conversation(executor)

    print("\n  All skills executed successfully. ✓")


if __name__ == "__main__":
    asyncio.run(main())
