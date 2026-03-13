"""Tests for SessionManager — backend API calls for session lifecycle."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from session_manager import SessionManager


@pytest.mark.asyncio
async def test_start_clinical_session(mock_httpx_success):
    mgr = SessionManager()
    with mock_httpx_success:
        session_id = await mgr.start_session(session_type="clinical")

    assert session_id == "test-session-123"
    assert mgr.is_active()
    assert mgr.is_clinical()
    assert not mgr.is_quick_consult()
    assert mgr.session_type == "clinical"


@pytest.mark.asyncio
async def test_start_quick_consult_session(mock_httpx_success):
    mgr = SessionManager()
    with mock_httpx_success:
        session_id = await mgr.start_session(session_type="quick_consult")

    assert session_id == "test-session-123"
    assert mgr.is_active()
    assert mgr.is_quick_consult()
    assert not mgr.is_clinical()


@pytest.mark.asyncio
async def test_start_session_failure():
    mock_response = MagicMock()
    mock_response.raise_for_status.side_effect = Exception("Connection refused")

    mock_client = AsyncMock()
    mock_client.post = AsyncMock(return_value=mock_response)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    mgr = SessionManager()
    with patch("session_manager.httpx.AsyncClient", return_value=mock_client):
        session_id = await mgr.start_session(session_type="clinical")

    assert session_id is None
    assert not mgr.is_active()
    assert mgr.session_type is None


@pytest.mark.asyncio
async def test_end_session(mock_httpx_success, mock_httpx_end_success):
    mgr = SessionManager()

    # Start first
    with mock_httpx_success:
        await mgr.start_session(session_type="clinical")

    assert mgr.is_active()

    # End
    with mock_httpx_end_success:
        result = await mgr.end_session()

    assert result is True
    assert not mgr.is_active()
    assert mgr.session_id is None
    assert mgr.session_type is None


@pytest.mark.asyncio
async def test_end_session_no_active_session():
    mgr = SessionManager()
    result = await mgr.end_session()
    assert result is False


@pytest.mark.asyncio
async def test_default_session_type_is_clinical(mock_httpx_success):
    mgr = SessionManager()
    with mock_httpx_success:
        await mgr.start_session()  # default param

    assert mgr.is_clinical()
