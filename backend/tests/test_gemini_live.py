"""
Tests for Gemini Live API bridge (gemini_live.py) and WebSocket endpoint.

Tests are grouped into:
  1. Unit — run_bridge logic with mocked Gemini session and WebSocket
  2. Unit — handle_tool_call dispatch
  3. Unit — _authenticate_ws token / api-key paths
  4. Integration — FastAPI WebSocket endpoint via httpx/starlette TestClient

All Gemini, Firebase, and MongoDB calls are mocked so no real credentials needed.

Run:
  pytest tests/test_gemini_live.py -v -s
"""

import asyncio
import struct
from typing import AsyncIterator
from unittest.mock import AsyncMock, MagicMock, patch, PropertyMock

import pytest
from google.genai import types

# ── shared event loop ─────────────────────────────────────────────────────────
pytestmark = pytest.mark.asyncio(loop_scope="module")


# ── helpers ───────────────────────────────────────────────────────────────────

def _pcm_frame(num_samples: int = 160) -> bytes:
    """Generate a minimal PCM frame: num_samples of silence (int16 zeros)."""
    return struct.pack(f"<{num_samples}h", *([0] * num_samples))


def _make_gemini_response(
    audio_data: bytes | None = None,
    text: str | None = None,
    tool_call=None,
) -> MagicMock:
    """Build a mock LiveServerMessage."""
    resp = MagicMock()
    resp.data = audio_data
    resp.text = text
    resp.tool_call = tool_call
    resp.server_content = None
    return resp


async def _async_iter(items):
    """Yield items as an async iterator."""
    for item in items:
        yield item


# ═══════════════════════════════════════════════════════════════════════════════
# 1. run_bridge — audio forwarding
# ═══════════════════════════════════════════════════════════════════════════════

class TestRunBridgeAudio:
    """Verify that audio frames flow correctly through the bridge."""

    async def test_client_audio_forwarded_to_gemini(self):
        """PCM chunks from the WebSocket client must be forwarded to Gemini send()."""
        from src.services import gemini_live

        frame = _pcm_frame()
        ws = AsyncMock()
        ws.iter_bytes = MagicMock(return_value=_async_iter([frame, frame]))

        gemini_session = AsyncMock()
        gemini_session.receive = MagicMock(return_value=_async_iter([]))  # no responses

        with patch.object(gemini_live, "_append_turn", new=AsyncMock()):
            await gemini_live.run_bridge(ws, gemini_session, "sess-001")

        assert gemini_session.send.call_count == 2
        call_arg = gemini_session.send.call_args_list[0][0][0]
        assert isinstance(call_arg, types.LiveClientRealtimeInput)
        assert call_arg.media_chunks[0].data == frame
        assert "audio/pcm" in call_arg.media_chunks[0].mime_type

    async def test_gemini_audio_forwarded_to_websocket(self):
        """Audio bytes in Gemini responses must be sent to the WebSocket client."""
        from src.services import gemini_live

        audio = _pcm_frame(320)
        ws = AsyncMock()
        ws.iter_bytes = MagicMock(return_value=_async_iter([]))  # client silent

        gemini_session = AsyncMock()
        gemini_session.receive = MagicMock(
            return_value=_async_iter([_make_gemini_response(audio_data=audio)])
        )

        with patch.object(gemini_live, "_append_turn", new=AsyncMock()):
            await gemini_live.run_bridge(ws, gemini_session, "sess-002")

        ws.send_bytes.assert_called_once_with(audio)

    async def test_empty_gemini_response_not_forwarded(self):
        """A response with no data and no text must not call send_bytes or send_text."""
        from src.services import gemini_live

        ws = AsyncMock()
        ws.iter_bytes = MagicMock(return_value=_async_iter([]))

        gemini_session = AsyncMock()
        gemini_session.receive = MagicMock(
            return_value=_async_iter([_make_gemini_response()])  # all None
        )

        with patch.object(gemini_live, "_append_turn", new=AsyncMock()):
            await gemini_live.run_bridge(ws, gemini_session, "sess-003")

        ws.send_bytes.assert_not_called()
        ws.send_text.assert_not_called()


# ═══════════════════════════════════════════════════════════════════════════════
# 2. run_bridge — text handling
# ═══════════════════════════════════════════════════════════════════════════════

class TestRunBridgeText:
    """Verify that Gemini text responses are persisted via _append_turn."""

    async def test_gemini_text_persisted(self):
        """Text in a Gemini response must be stored via _append_turn."""
        from src.services import gemini_live

        ws = AsyncMock()
        ws.iter_bytes = MagicMock(return_value=_async_iter([]))

        gemini_session = AsyncMock()
        gemini_session.receive = MagicMock(
            return_value=_async_iter([
                _make_gemini_response(text="Patient appears stable.")
            ])
        )

        append = AsyncMock()
        with patch.object(gemini_live, "_append_turn", new=append):
            await gemini_live.run_bridge(ws, gemini_session, "sess-004")

        append.assert_called_once_with("sess-004", "assistant", "Patient appears stable.", "gemini_response")

    async def test_multiple_text_responses_all_persisted(self):
        """Each text response must produce one _append_turn call."""
        from src.services import gemini_live

        ws = AsyncMock()
        ws.iter_bytes = MagicMock(return_value=_async_iter([]))

        texts = ["First observation.", "Second observation.", "Third."]
        gemini_session = AsyncMock()
        gemini_session.receive = MagicMock(
            return_value=_async_iter([_make_gemini_response(text=t) for t in texts])
        )

        append = AsyncMock()
        with patch.object(gemini_live, "_append_turn", new=append):
            await gemini_live.run_bridge(ws, gemini_session, "sess-005")

        assert append.call_count == 3
        stored = [c.args[2] for c in append.call_args_list]
        assert stored == texts


# ═══════════════════════════════════════════════════════════════════════════════
# 3. handle_tool_call — dispatch
# ═══════════════════════════════════════════════════════════════════════════════

class TestHandleToolCall:
    """Verify handle_tool_call dispatches to the right service function."""

    def _make_tool_call(self, name: str, **kwargs):
        fn = MagicMock()
        fn.name = name
        fn.args = kwargs
        tc = MagicMock()
        tc.function_calls = [fn]
        return tc

    async def test_lookup_contact_dispatched(self):
        from src.services import gemini_live

        tc = self._make_tool_call("lookup_contact", query="cardiologist")
        mock_result = {"contacts": [{"name": "Dr. Heart", "phone": "+1555"}]}

        with (
            patch("src.services.twilio_service.lookup_contact", new=AsyncMock(return_value=mock_result)),
            patch.object(gemini_live, "_append_turn", new=AsyncMock()),
        ):
            resp = await gemini_live.handle_tool_call(tc, "sess-006")

        assert resp.name == "lookup_contact"
        assert resp.response == mock_result

    async def test_send_whatsapp_dispatched(self):
        from src.services import gemini_live

        tc = self._make_tool_call(
            "send_whatsapp_message",
            phone_number="+15551234567",
            recipient_name="Dr. Heart",
            message="Patient stable.",
        )
        mock_result = {"success": True, "channel": "whatsapp", "sid": "SM123"}

        with (
            patch("src.services.twilio_service.send_whatsapp_message", new=AsyncMock(return_value=mock_result)),
            patch.object(gemini_live, "_append_turn", new=AsyncMock()),
        ):
            resp = await gemini_live.handle_tool_call(tc, "sess-007")

        assert resp.name == "send_whatsapp_message"
        assert resp.response["success"] is True

    async def test_notify_contact_medium_priority(self):
        from src.services import gemini_live

        tc = self._make_tool_call(
            "notify_contact",
            phone_number="+15551234567",
            recipient_name="Dr. Heart",
            message="Routine update.",
            priority="medium",
        )
        mock_result = {"success": True, "channel": "whatsapp", "sid": "SM456"}

        with (
            patch.object(gemini_live, "_run_notification_agent", new=AsyncMock(return_value=mock_result)),
            patch.object(gemini_live, "_append_turn", new=AsyncMock()),
        ):
            resp = await gemini_live.handle_tool_call(tc, "sess-008")

        assert resp.name == "notify_contact"
        assert resp.response["channel"] == "whatsapp"

    async def test_unknown_tool_returns_error(self):
        from src.services import gemini_live

        tc = self._make_tool_call("unknown_tool", foo="bar")

        with patch.object(gemini_live, "_append_turn", new=AsyncMock()):
            resp = await gemini_live.handle_tool_call(tc, "sess-009")

        assert "error" in resp.response
        assert "unknown_tool" in resp.response["error"].lower()


# ═══════════════════════════════════════════════════════════════════════════════
# 4. _authenticate_ws
# ═══════════════════════════════════════════════════════════════════════════════

class TestAuthenticateWs:
    """Test WebSocket authentication paths."""

    async def _call(self, token=None, api_key=None):
        from src.api.websocket import _authenticate_ws
        ws = AsyncMock()
        return await _authenticate_ws(ws, token, api_key), ws

    async def test_valid_firebase_token(self):
        decoded = {"uid": "user-123", "email": "doc@hospital.org"}
        with patch("firebase_admin.auth.verify_id_token", return_value=decoded):
            result, ws = await self._call(token="valid-firebase-jwt")

        assert result["sub"] == "user-123"
        assert result["email"] == "doc@hospital.org"
        ws.close.assert_not_called()

    async def test_invalid_token_closes_socket(self):
        with patch("firebase_admin.auth.verify_id_token", side_effect=Exception("bad token")):
            result, ws = await self._call(token="bad-token")

        assert result is None
        ws.close.assert_called_once()
        assert ws.close.call_args.kwargs.get("code") == 4001 or ws.close.call_args.args[0] == 4001

    async def test_no_auth_closes_socket(self):
        result, ws = await self._call()
        assert result is None
        ws.close.assert_called_once()

    async def test_valid_api_key(self):
        import bcrypt
        raw_key = "test-hardware-key"
        key_hash = bcrypt.hashpw(raw_key.encode(), bcrypt.gensalt()).decode()
        doc = {"key_hash": key_hash, "active": True}

        with patch("src.db.mongo.api_keys") as mock_col:
            mock_col.return_value.find_one = AsyncMock(return_value=doc)
            result, ws = await self._call(api_key=raw_key)

        assert result["sub"] == "hardware"
        ws.close.assert_not_called()

    async def test_wrong_api_key_closes_socket(self):
        import bcrypt
        key_hash = bcrypt.hashpw(b"correct-key", bcrypt.gensalt()).decode()
        doc = {"key_hash": key_hash, "active": True}

        with patch("src.db.mongo.api_keys") as mock_col:
            mock_col.return_value.find_one = AsyncMock(return_value=doc)
            result, ws = await self._call(api_key="wrong-key")

        assert result is None
        ws.close.assert_called_once()


# ═══════════════════════════════════════════════════════════════════════════════
# 5. open_live_session — config verification
# ═══════════════════════════════════════════════════════════════════════════════

class TestOpenLiveSession:
    """Verify the Gemini Live session is configured correctly."""

    @pytest.mark.asyncio(loop_scope=None)  # sync test — opt out of module loop scope
    def test_returns_context_manager(self):
        """open_live_session() must return an async context manager (not a coroutine)."""
        from src.services.gemini_live import open_live_session
        import inspect

        result = open_live_session()
        # Must have __aenter__ / __aexit__ — i.e. be an async context manager
        assert hasattr(result, "__aenter__"), "open_live_session() must return an async context manager"
        assert hasattr(result, "__aexit__")
        assert not inspect.iscoroutine(result), "Must not be a bare coroutine — use 'async with', not 'await'"

    def test_system_prompt_content(self):
        """System prompt must contain key Minerva directives."""
        from src.services.gemini_live import MINERVA_SYSTEM_PROMPT

        assert "Minerva" in MINERVA_SYSTEM_PROMPT
        assert "lookup_contact" in MINERVA_SYSTEM_PROMPT
        assert "notify_contact" in MINERVA_SYSTEM_PROMPT
        assert "medium" in MINERVA_SYSTEM_PROMPT
        assert "high" in MINERVA_SYSTEM_PROMPT

    def test_tools_declared(self):
        """gemini_live_tools must declare lookup_contact, send_whatsapp_message, notify_contact."""
        from src.services.gemini_live import gemini_live_tools

        names = {fd.name for fd in gemini_live_tools.function_declarations}
        assert "lookup_contact" in names
        assert "send_whatsapp_message" in names
        assert "notify_contact" in names


# ═══════════════════════════════════════════════════════════════════════════════
# 6. WebSocket endpoint — integration via FastAPI TestClient
# ═══════════════════════════════════════════════════════════════════════════════

class TestWebSocketEndpoint:
    """Test the /ws/session/{session_id} endpoint using FastAPI's test WebSocket client."""

    @pytest.fixture(scope="class")
    def app(self):
        from fastapi import FastAPI
        from src.api.websocket import router
        app = FastAPI()
        app.include_router(router)
        return app

    async def test_missing_auth_closes_connection(self, app):
        """No token and no api_key → connection must be rejected."""
        from starlette.testclient import TestClient
        client = TestClient(app)

        with patch("src.db.mongo.sessions") as mock_sessions:
            mock_sessions.return_value.find_one = AsyncMock(return_value=None)
            with pytest.raises(Exception):
                with client.websocket_connect("/ws/session/test-sess"):
                    pass  # should not reach here

    async def test_session_not_found_closes_connection(self, app):
        """Valid token but non-existent session → close with 4004."""
        from starlette.testclient import TestClient
        client = TestClient(app)

        decoded = {"uid": "user-1", "email": "doc@h.org", "sub": "user-1"}
        with (
            patch("firebase_admin.auth.verify_id_token", return_value=decoded),
            patch("src.db.mongo.sessions") as mock_sessions,
        ):
            mock_sessions.return_value.find_one = AsyncMock(return_value=None)
            with pytest.raises(Exception):
                with client.websocket_connect("/ws/session/ghost-sess?token=valid"):
                    pass

    async def test_audio_echoed_back_through_bridge(self, app):
        """
        With a valid session and a mock Gemini that echoes audio back,
        the client should receive the same bytes it prompted.
        """
        from starlette.testclient import TestClient
        client = TestClient(app)

        session_doc = {
            "session_id": "echo-sess",
            "status": "active",
            "user_id": "user-1",
        }
        audio_frame = _pcm_frame(160)
        decoded_token = {"uid": "user-1", "email": "doc@h.org", "sub": "user-1"}

        # Mock Gemini session: echoes the audio frame back once
        mock_gemini = AsyncMock()
        mock_gemini.receive = MagicMock(
            return_value=_async_iter([_make_gemini_response(audio_data=audio_frame)])
        )

        from contextlib import asynccontextmanager

        @asynccontextmanager
        async def mock_open_live():
            yield mock_gemini

        with (
            patch("firebase_admin.auth.verify_id_token", return_value=decoded_token),
            patch("src.db.mongo.sessions") as mock_sessions,
            patch("src.services.gemini_live.open_live_session", return_value=mock_open_live()),
            patch("src.services.gemini_live._append_turn", new=AsyncMock()),
        ):
            mock_sessions.return_value.find_one = AsyncMock(return_value=session_doc)
            with client.websocket_connect("/ws/session/echo-sess?token=valid") as ws:
                received = ws.receive_bytes()
                assert received == audio_frame
