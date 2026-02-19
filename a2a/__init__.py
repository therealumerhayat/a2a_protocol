"""
a2a — Agent-to-Agent Protocol Library
======================================
A clean, async-first implementation of the A2A protocol in Python.

Public surface
--------------
  AgentCard        — metadata & capability descriptor for an agent
  AgentSkill       — individual capability an agent can expose
  AgentExecutor    — routes incoming requests to the right skill
  A2AProtocol      — thin protocol layer (request/response envelope)
  StreamingMixin   — async generator helpers for streamed responses
  ConversationStore— in-memory multi-turn session management
"""

from .agent_card import AgentCard, AgentMetadata
from .agent_skills import (
    AgentSkill,
    SummarizationSkill,
    ClassificationSkill,
    ConversationSkill,
)
from .executor import AgentExecutor
from .protocol import A2AProtocol, A2ARequest, A2AResponse
from .streaming import StreamingMixin, token_stream
from .multiturn import ConversationStore, ConversationSession

__all__ = [
    "AgentCard",
    "AgentMetadata",
    "AgentSkill",
    "SummarizationSkill",
    "ClassificationSkill",
    "ConversationSkill",
    "AgentExecutor",
    "A2AProtocol",
    "A2ARequest",
    "A2AResponse",
    "StreamingMixin",
    "token_stream",
    "ConversationStore",
    "ConversationSession",
]

__version__ = "1.0.0"
__author__ = "Muhammad Umer"
