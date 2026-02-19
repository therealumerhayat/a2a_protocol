"""
executor.py
===========
The AgentExecutor is the central dispatch layer of the A2A protocol stack.

Responsibilities
----------------
  - Maintain a registry of AgentSkill instances
  - Validate that an incoming request targets a known skill
  - Delegate execution to the correct skill
  - Support both one-shot (execute) and streaming (stream) modes
  - Handle errors cleanly and emit structured error responses
  - Log every significant lifecycle event

Usage
-----
    executor = AgentExecutor()
    executor.register(SummarizationSkill())
    executor.register(ClassificationSkill())

    # One-shot
    result = await executor.execute("summarization", {"text": "..."})

    # Streaming
    async for chunk in executor.stream("conversation", {"message": "Hello"}):
        print(chunk, end="", flush=True)
"""

from __future__ import annotations

import logging
from typing import Any, AsyncGenerator

from .agent_skills import AgentSkill

logger = logging.getLogger("a2a.executor")


class SkillNotFoundError(Exception):
    """Raised when a request targets a skill ID that is not registered."""


class SkillExecutionError(Exception):
    """Raised when a skill raises an unhandled exception during execution."""


class AgentExecutor:
    """
    Routes A2A requests to registered skills and handles the full
    execution lifecycle — validation, dispatch, error handling, and logging.
    """

    def __init__(self) -> None:
        self._registry: dict[str, AgentSkill] = {}
        logger.info("AgentExecutor initialised (empty registry).")

    # ------------------------------------------------------------------ #
    # Registry management                                                  #
    # ------------------------------------------------------------------ #

    def register(self, skill: AgentSkill) -> None:
        """
        Add a skill to the executor registry.
        Raises ValueError if a skill with the same ID is already registered.
        """
        if skill.skill_id in self._registry:
            raise ValueError(
                f"Skill '{skill.skill_id}' is already registered. "
                "Unregister it first or use a unique skill_id."
            )
        self._registry[skill.skill_id] = skill
        logger.info("Registered skill: '%s' (%s)", skill.skill_id, skill.name)

    def unregister(self, skill_id: str) -> None:
        """Remove a skill from the registry by its ID."""
        if skill_id not in self._registry:
            raise SkillNotFoundError(f"Cannot unregister unknown skill '{skill_id}'.")
        del self._registry[skill_id]
        logger.info("Unregistered skill: '%s'", skill_id)

    def list_skills(self) -> list[dict[str, Any]]:
        """Return descriptor dicts for all registered skills."""
        return [skill.describe() for skill in self._registry.values()]

    # ------------------------------------------------------------------ #
    # Execution                                                            #
    # ------------------------------------------------------------------ #

    async def execute(
        self, skill_id: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        """
        Execute a skill in one-shot mode and return the full result dict.

        Parameters
        ----------
        skill_id : str
            The ID of the target skill.
        payload : dict
            Raw input payload — skill-specific schema will validate it.

        Returns
        -------
        dict
            A structured response dict with keys: skill_id, status, result.

        Raises
        ------
        SkillNotFoundError  — if skill_id is not registered.
        SkillExecutionError — if the skill raises during execution.
        """
        skill = self._get_skill(skill_id)
        logger.info("Executing skill '%s' | payload keys: %s", skill_id, list(payload))

        try:
            result = await skill.execute(payload)
        except Exception as exc:
            logger.exception("Skill '%s' raised an error: %s", skill_id, exc)
            raise SkillExecutionError(
                f"Skill '{skill_id}' failed: {exc}"
            ) from exc

        logger.info("Skill '%s' completed successfully.", skill_id)
        return {
            "skill_id": skill_id,
            "status": "success",
            "result": result,
        }

    async def stream(
        self, skill_id: str, payload: dict[str, Any]
    ) -> AsyncGenerator[str, None]:
        """
        Execute a skill in streaming mode, yielding text chunks as they arrive.

        If the skill does not support streaming, a single chunk containing
        the full result is yielded (graceful degradation).

        Parameters
        ----------
        skill_id : str
        payload  : dict

        Yields
        ------
        str — text chunks as they are produced by the skill.
        """
        skill = self._get_skill(skill_id)

        if not skill.streaming_supported:
            logger.warning(
                "Skill '%s' does not support streaming; falling back to one-shot.",
                skill_id,
            )
            result = await self.execute(skill_id, payload)
            yield str(result["result"])
            return

        logger.info("Streaming skill '%s'.", skill_id)
        try:
            async for chunk in skill.stream(payload):
                yield chunk
        except Exception as exc:
            logger.exception("Streaming error in skill '%s': %s", skill_id, exc)
            yield f"[ERROR] {exc}"

    # ------------------------------------------------------------------ #
    # Internal helpers                                                     #
    # ------------------------------------------------------------------ #

    def _get_skill(self, skill_id: str) -> AgentSkill:
        """Retrieve a skill or raise SkillNotFoundError."""
        skill = self._registry.get(skill_id)
        if skill is None:
            registered = list(self._registry.keys())
            raise SkillNotFoundError(
                f"Unknown skill '{skill_id}'. "
                f"Registered skills: {registered}"
            )
        return skill
