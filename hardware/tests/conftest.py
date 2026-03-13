"""Shared fixtures for hardware tests."""
import asyncio
import sys
import os
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# Add hardware root to sys.path so imports resolve
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


@pytest.fixture
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def wake_event_queue():
    return asyncio.Queue()


@pytest.fixture
def mic_audio_queue():
    return asyncio.Queue(maxsize=100)


@pytest.fixture
def playback_queue():
    return asyncio.Queue(maxsize=100)


@pytest.fixture
def session_mgr():
    from session_manager import SessionManager
    return SessionManager()


@pytest.fixture
def mock_httpx_success():
    """Mock httpx.AsyncClient to return a successful session start response."""
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.raise_for_status = MagicMock()
    mock_response.json.return_value = {"session_id": "test-session-123"}

    mock_client = AsyncMock()
    mock_client.post = AsyncMock(return_value=mock_response)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    return patch("session_manager.httpx.AsyncClient", return_value=mock_client)


@pytest.fixture
def mock_httpx_end_success():
    """Mock httpx.AsyncClient for successful session end."""
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.raise_for_status = MagicMock()

    mock_client = AsyncMock()
    mock_client.post = AsyncMock(return_value=mock_response)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    return patch("session_manager.httpx.AsyncClient", return_value=mock_client)
