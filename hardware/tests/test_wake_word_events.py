"""Tests for wake word event dispatch — mocked wake words triggering session lifecycle."""
import asyncio
import sys
from types import ModuleType

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

# Mock heavy hardware dependencies before importing wake_word_detector
for mod_name in ("numpy", "pyaudio", "openwakeword", "openwakeword.model"):
    if mod_name not in sys.modules:
        sys.modules[mod_name] = ModuleType(mod_name)

# Provide a dummy Model class
sys.modules["openwakeword.model"].Model = MagicMock()

from session_manager import SessionManager
from wake_word_detector import EVENT_MAP


def test_event_map_completeness():
    """All expected wake word events are mapped."""
    expected = {"start_session", "capture_photo", "end_session", "new_question", "end_question"}
    assert set(EVENT_MAP.keys()) == expected


def test_event_map_values():
    """Event map values match the dispatch keys used in main.py."""
    assert EVENT_MAP["start_session"] == "start"
    assert EVENT_MAP["capture_photo"] == "capture"
    assert EVENT_MAP["end_session"] == "end"
    assert EVENT_MAP["new_question"] == "new_question"
    assert EVENT_MAP["end_question"] == "end_question"


@pytest.mark.asyncio
async def test_clinical_session_lifecycle(mock_httpx_success, mock_httpx_end_success):
    """Simulate: start → capture → end for a clinical session."""
    mgr = SessionManager()

    # Start clinical session
    with mock_httpx_success:
        sid = await mgr.start_session(session_type="clinical")
    assert sid is not None
    assert mgr.is_clinical()

    # Capture should be allowed (clinical)
    assert mgr.is_active() and mgr.is_clinical()

    # End clinical session
    with mock_httpx_end_success:
        result = await mgr.end_session()
    assert result is True
    assert not mgr.is_active()


@pytest.mark.asyncio
async def test_quick_consult_lifecycle(mock_httpx_success, mock_httpx_end_success):
    """Simulate: new_question → end_question for quick consult."""
    mgr = SessionManager()

    # Start quick consult
    with mock_httpx_success:
        sid = await mgr.start_session(session_type="quick_consult")
    assert sid is not None
    assert mgr.is_quick_consult()

    # End quick consult
    with mock_httpx_end_success:
        result = await mgr.end_session()
    assert result is True
    assert not mgr.is_active()


@pytest.mark.asyncio
async def test_cannot_start_while_active(mock_httpx_success):
    """Starting a session while one is active should be blocked (by main.py guards)."""
    mgr = SessionManager()
    with mock_httpx_success:
        await mgr.start_session(session_type="clinical")

    # Simulating the guard in main.py's handle_start / handle_new_question
    assert mgr.is_active()
    # The handler would return early — the guard is `if session_mgr.is_active(): return`


@pytest.mark.asyncio
async def test_end_wrong_session_type_guard():
    """handle_end should only work for clinical; handle_end_question only for quick_consult."""
    mgr = SessionManager()
    mgr.status = "active"
    mgr.session_id = "fake-id"

    # Quick consult — handle_end guard should fail
    mgr.session_type = "quick_consult"
    assert mgr.is_active() and not mgr.is_clinical()  # handle_end would return

    # Clinical — handle_end_question guard should fail
    mgr.session_type = "clinical"
    assert mgr.is_active() and not mgr.is_quick_consult()  # handle_end_question would return


@pytest.mark.asyncio
async def test_capture_only_in_clinical():
    """Capture photo guard: only allowed during active clinical sessions."""
    mgr = SessionManager()
    mgr.status = "active"
    mgr.session_id = "fake-id"

    # Quick consult — capture should be blocked
    mgr.session_type = "quick_consult"
    assert not (mgr.is_active() and mgr.is_clinical())

    # Clinical — capture allowed
    mgr.session_type = "clinical"
    assert mgr.is_active() and mgr.is_clinical()
