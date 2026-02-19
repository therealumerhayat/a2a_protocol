"""
server/routes.py
================
All FastAPI routes for the A2A server.

Endpoints
---------
GET  /                         Health check and welcome message
GET  /agent-card               Returns the full AgentCard JSON
GET  /skills                   Lists registered skill IDs and metadata
POST /execute                  One-shot skill execution (sync)
WS   /ws/stream                WebSocket streaming endpoint

The routes module only wires HTTP/WS to the application layer —
all business logic lives in the a2a package's Executor and Protocol.
"""

from __future__ import annotations

import json
import logging
import time

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from a2a.executor import AgentExecutor, SkillNotFoundError, SkillExecutionError
from a2a.multiturn import ConversationStore
from a2a.protocol import A2AProtocol, A2ARequest
from a2a.streaming import build_ws_chunk, build_ws_done, build_ws_error

logger = logging.getLogger("a2a.server.routes")

router = APIRouter()


# ======================================================================= #
# Dependency injection shims                                               #
# ======================================================================= #
# These are set once by app.py after the executor and store are created.
_executor: AgentExecutor | None = None
_store: ConversationStore | None = None
_agent_card_dict: dict | None = None


def init_routes(
    executor: AgentExecutor,
    store: ConversationStore,
    agent_card_dict: dict,
) -> None:
    """Called from app.py at startup to inject shared singletons."""
    global _executor, _store, _agent_card_dict
    _executor = executor
    _store = store
    _agent_card_dict = agent_card_dict


def _get_executor() -> AgentExecutor:
    assert _executor is not None, "Routes not initialised — call init_routes() first."
    return _executor


def _get_store() -> ConversationStore:
    assert _store is not None
    return _store


# ======================================================================= #
# REST Endpoints                                                            #
# ======================================================================= #


@router.get("/", tags=["Health"])
async def health_check():
    """Basic liveness probe — returns server status and agent name."""
    return {
        "status": "online",
        "agent": _agent_card_dict.get("name") if _agent_card_dict else "unknown",
        "protocol": "a2a/1.0",
    }


@router.get("/agent-card", tags=["Discovery"])
async def get_agent_card():
    """
    Return the full AgentCard for this agent.

    Other agents call this endpoint during discovery to learn about
    the skills this agent offers and how to communicate with it.
    """
    if _agent_card_dict is None:
        raise HTTPException(status_code=503, detail="Agent not yet initialised.")
    return _agent_card_dict


@router.get("/skills", tags=["Discovery"])
async def list_skills():
    """Return a summary list of all registered skills."""
    executor = _get_executor()
    return {"skills": executor.list_skills()}


@router.post("/execute", tags=["Execution"])
async def execute_skill(request_body: dict):
    """
    One-shot skill execution — full result returned in a single response.

    Request body must conform to the A2ARequest envelope schema:
        {
            "skill_id": "summarization",
            "payload": { "text": "...", "max_sentences": 2 },
            "conversation_id": "conv-abc123"   // optional
        }
    """
    executor = _get_executor()
    store = _get_store()

    # Parse and validate the envelope.
    try:
        a2a_request: A2ARequest = A2AProtocol.parse_request(request_body)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors())

    # Hydrate multi-turn history when a conversation_id is provided.
    payload = dict(a2a_request.payload)
    if a2a_request.conversation_id:
        history = store.get_history(a2a_request.conversation_id)
        payload.setdefault("history", history)

    # Execute skill and time it.
    t0 = time.perf_counter()
    try:
        raw_result = await executor.execute(a2a_request.skill_id, payload)
    except SkillNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except SkillExecutionError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 3)

    # Record exchange in session store when multi-turn is active.
    if a2a_request.conversation_id:
        user_msg = payload.get("message") or payload.get("text", "")
        assistant_reply = str(raw_result.get("result", ""))
        store.record_exchange(
            a2a_request.conversation_id, user_msg, assistant_reply
        )

    # Build and return the protocol-wrapped response.
    response = A2AProtocol.build_response(
        a2a_request, raw_result, processing_time_ms=elapsed_ms
    )
    return response.model_dump()


@router.get("/conversations", tags=["Multi-turn"])
async def list_conversations():
    """Return metadata for all active conversation sessions."""
    store = _get_store()
    return {
        "session_count": store.session_count,
        "sessions": store.list_sessions(),
    }


@router.delete("/conversations/{conversation_id}", tags=["Multi-turn"])
async def clear_conversation(conversation_id: str):
    """Delete a conversation session and its history."""
    store = _get_store()
    removed = store.clear_session(conversation_id)
    if not removed:
        raise HTTPException(
            status_code=404,
            detail=f"No session found for conversation_id '{conversation_id}'.",
        )
    return {"status": "cleared", "conversation_id": conversation_id}


# ======================================================================= #
# WebSocket Streaming Endpoint                                              #
# ======================================================================= #


@router.websocket("/ws/stream")
async def websocket_stream(websocket: WebSocket):
    """
    WebSocket endpoint for real-time streamed skill execution.

    Protocol
    --------
    1. Client connects to ws://host/ws/stream
    2. Client sends a JSON string conforming to A2ARequest
    3. Server streams chunks:
         {"type": "chunk", "seq": 0, "content": "Hello "}
         {"type": "chunk", "seq": 1, "content": "world!"}
    4. Server sends terminal message:
         {"type": "done", "total_chunks": 2}
    5. On error:
         {"type": "error", "message": "..."}
    """
    executor = _get_executor()
    await websocket.accept()

    try:
        raw_text = await websocket.receive_text()
        try:
            raw_dict = json.loads(raw_text)
            a2a_request = A2AProtocol.parse_request(raw_dict)
        except (json.JSONDecodeError, ValidationError) as exc:
            await websocket.send_text(
                json.dumps(build_ws_error(f"Invalid request: {exc}"))
            )
            await websocket.close()
            return

        seq = 0
        try:
            async for chunk in executor.stream(a2a_request.skill_id, a2a_request.payload):
                msg = build_ws_chunk(chunk, seq)
                await websocket.send_text(json.dumps(msg))
                seq += 1
        except SkillNotFoundError as exc:
            await websocket.send_text(json.dumps(build_ws_error(str(exc))))
            return

        await websocket.send_text(json.dumps(build_ws_done(seq)))

    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected cleanly.")
    except Exception as exc:
        logger.exception("Unexpected WebSocket error: %s", exc)
        try:
            await websocket.send_text(json.dumps(build_ws_error(str(exc))))
        except Exception:
            pass
