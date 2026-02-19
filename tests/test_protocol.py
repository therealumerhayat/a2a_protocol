"""
tests/test_protocol.py
======================
Unit tests for the A2A protocol envelope (A2ARequest, A2AResponse, A2AProtocol).
"""

import pytest
from pydantic import ValidationError

from a2a.protocol import (
    A2AProtocol,
    A2ARequest,
    A2AResponse,
    ExecutionMode,
    ResponseStatus,
)


class TestA2ARequest:
    def test_minimal_valid_request(self):
        req = A2ARequest(skill_id="summarization", payload={"text": "hello world here"})
        assert req.skill_id == "summarization"
        assert req.mode == ExecutionMode.SYNC
        assert req.message_id  # auto-generated

    def test_streaming_mode(self):
        req = A2ARequest(skill_id="conversation", payload={}, mode="streaming")
        assert req.mode == ExecutionMode.STREAMING

    def test_conversation_id_optional(self):
        req = A2ARequest(skill_id="x", payload={})
        assert req.conversation_id is None

    def test_conversation_id_set(self):
        req = A2ARequest(skill_id="x", payload={}, conversation_id="conv-abc")
        assert req.conversation_id == "conv-abc"

    def test_missing_skill_id_raises(self):
        with pytest.raises(ValidationError):
            A2ARequest(payload={})  # skill_id is required

    def test_message_id_uniqueness(self):
        r1 = A2ARequest(skill_id="x", payload={})
        r2 = A2ARequest(skill_id="x", payload={})
        assert r1.message_id != r2.message_id


class TestA2AResponse:
    def test_ok_factory(self):
        resp = A2AResponse.ok(
            message_id="msg-001",
            skill_id="summarization",
            result={"summary": "Short."},
        )
        assert resp.status == ResponseStatus.SUCCESS
        assert resp.error is None
        assert resp.result["summary"] == "Short."

    def test_error_factory(self):
        resp = A2AResponse.error(
            message_id="msg-002",
            skill_id="classification",
            error_message="Something went wrong.",
        )
        assert resp.status == ResponseStatus.ERROR
        assert resp.result is None
        assert "wrong" in resp.error

    def test_processing_time_optional(self):
        resp = A2AResponse.ok("m", "s", {})
        assert resp.processing_time_ms is None

        resp2 = A2AResponse.ok("m", "s", {}, processing_time_ms=42.5)
        assert resp2.processing_time_ms == 42.5


class TestA2AProtocol:
    def test_parse_request_valid(self):
        raw = {"skill_id": "summarization", "payload": {"text": "test text here"}}
        req = A2AProtocol.parse_request(raw)
        assert isinstance(req, A2ARequest)

    def test_parse_request_invalid(self):
        with pytest.raises(ValidationError):
            A2AProtocol.parse_request({"payload": {}})  # missing skill_id

    def test_build_response_correlates_message_id(self):
        req = A2ARequest(skill_id="conv", payload={})
        resp = A2AProtocol.build_response(req, {"reply": "Hi"})
        assert resp.message_id == req.message_id
        assert resp.skill_id == req.skill_id

    def test_build_error_correlates(self):
        req = A2ARequest(skill_id="conv", payload={})
        resp = A2AProtocol.build_error(req, "Something failed.")
        assert resp.status == ResponseStatus.ERROR
        assert resp.message_id == req.message_id

    def test_is_streaming_false_by_default(self):
        req = A2ARequest(skill_id="x", payload={})
        assert A2AProtocol.is_streaming(req) is False

    def test_is_streaming_true_when_set(self):
        req = A2ARequest(skill_id="x", payload={}, mode="streaming")
        assert A2AProtocol.is_streaming(req) is True
