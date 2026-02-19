"""
server/app.py
=============
FastAPI application factory and server entry point.

This module:
  1. Creates and configures the FastAPI app
  2. Registers all A2A skills with the executor
  3. Builds the AgentCard from registered skills
  4. Attaches routes to the app
  5. Exposes a `main()` function to start Uvicorn

Run the server
--------------
    python -m server.app
    # or
    uvicorn server.app:app --host 0.0.0.0 --port 8000 --reload
"""

from __future__ import annotations

import logging
import sys

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from a2a.agent_card import AgentCard, AgentMetadata, SkillReference
from a2a.agent_skills import (
    ClassificationSkill,
    ConversationSkill,
    SummarizationSkill,
)
from a2a.executor import AgentExecutor
from a2a.multiturn import ConversationStore
from server.config import config
from server.routes import init_routes, router

# ------------------------------------------------------------------ #
# Logging setup                                                        #
# ------------------------------------------------------------------ #
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL, logging.INFO),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
    stream=sys.stdout,
)
logger = logging.getLogger("a2a.server.app")


# ======================================================================= #
# Application factory                                                       #
# ======================================================================= #


def create_app() -> FastAPI:
    """
    Build and return the fully-configured FastAPI application.
    Called once at module import so `uvicorn server.app:app` works.
    """

    # 1. Instantiate shared singletons
    executor = AgentExecutor()
    store = ConversationStore()

    # 2. Register skills
    skills_to_register = [
        SummarizationSkill(),
        ClassificationSkill(),
        ConversationSkill(),
    ]
    for skill in skills_to_register:
        executor.register(skill)

    # 3. Build AgentCard from registered skills
    skill_refs = [
        SkillReference(
            skill_id=s.skill_id,
            name=s.name,
            description=s.description,
            streaming_supported=s.streaming_supported,
        )
        for s in skills_to_register
    ]

    agent_card = AgentCard(
        agent_id=config.AGENT_ID,
        name=config.AGENT_NAME,
        description=config.AGENT_DESCRIPTION,
        version=config.AGENT_VERSION,
        protocol_version=config.PROTOCOL_VERSION,
        skills=skill_refs,
        supports_streaming=any(s.streaming_supported for s in skills_to_register),
        supports_multiturn=True,
        base_url=config.BASE_URL,
        metadata=AgentMetadata(tags=["reference", "a2a", "python"]),
    )

    # 4. Create FastAPI app
    app = FastAPI(
        title=config.AGENT_NAME,
        description=(
            "A production-quality reference implementation of the "
            "Agent-to-Agent (A2A) protocol built with FastAPI and Pydantic."
        ),
        version=config.AGENT_VERSION,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # 5. CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 6. Inject singletons into routes, then mount router
    init_routes(executor, store, agent_card.model_dump())
    app.include_router(router)

    @app.on_event("startup")
    async def _on_startup() -> None:
        logger.info(
            "A2A server started | agent=%s | base_url=%s | skills=%s",
            config.AGENT_NAME,
            config.BASE_URL,
            [s.skill_id for s in skills_to_register],
        )

    @app.on_event("shutdown")
    async def _on_shutdown() -> None:
        logger.info("A2A server shutting down.")

    return app


# Module-level app instance — required for `uvicorn server.app:app`
app = create_app()


# ======================================================================= #
# CLI entry point                                                           #
# ======================================================================= #


def main() -> None:
    """Start the Uvicorn server directly via `python -m server.app`."""
    uvicorn.run(
        "server.app:app",
        host=config.HOST,
        port=config.PORT,
        reload=True,
        log_level=config.LOG_LEVEL.lower(),
    )


if __name__ == "__main__":
    main()
