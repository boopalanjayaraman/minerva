"""Tests for AudioStreamer — WebSocket connection and queue routing."""
import asyncio
import json

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from audio_streamer import AudioStreamer


@pytest.mark.asyncio
async def test_streamer_init_without_video():
    """AudioStreamer without video_frame_queue should not stream video."""
    s = AudioStreamer("sid-1", asyncio.Queue(), asyncio.Queue())
    assert s.video_frame_queue is None


@pytest.mark.asyncio
async def test_streamer_init_with_video():
    """AudioStreamer with video_frame_queue should be set."""
    vq = asyncio.Queue()
    s = AudioStreamer("sid-1", asyncio.Queue(), asyncio.Queue(), video_frame_queue=vq)
    assert s.video_frame_queue is vq


@pytest.mark.asyncio
async def test_send_loop_sends_mic_data():
    """_send_loop drains mic_audio_queue and sends binary data."""
    mic_q = asyncio.Queue()
    s = AudioStreamer("sid-1", mic_q, asyncio.Queue())
    s._stop = asyncio.Event()

    mock_ws = AsyncMock()

    # Put some audio chunks then signal stop
    await mic_q.put(b"chunk1")
    await mic_q.put(b"chunk2")

    async def stop_after_drain():
        while not mic_q.empty():
            await asyncio.sleep(0.05)
        await asyncio.sleep(0.1)
        s._stop.set()

    await asyncio.gather(
        s._send_loop(mock_ws),
        stop_after_drain(),
    )

    calls = [c.args[0] for c in mock_ws.send.call_args_list]
    assert b"chunk1" in calls
    assert b"chunk2" in calls


@pytest.mark.asyncio
async def test_video_send_loop_sends_json():
    """_video_send_loop sends base64 frame data as JSON."""
    video_q = asyncio.Queue()
    s = AudioStreamer("sid-1", asyncio.Queue(), asyncio.Queue(), video_frame_queue=video_q)
    s._stop = asyncio.Event()

    mock_ws = AsyncMock()

    await video_q.put("base64imagedata")

    async def stop_soon():
        while not video_q.empty():
            await asyncio.sleep(0.05)
        await asyncio.sleep(0.1)
        s._stop.set()

    await asyncio.gather(
        s._video_send_loop(mock_ws),
        stop_soon(),
    )

    sent = mock_ws.send.call_args_list[0].args[0]
    parsed = json.loads(sent)
    assert parsed["type"] == "video_frame"
    assert parsed["data"] == "base64imagedata"


@pytest.mark.asyncio
async def test_receive_loop_routes_binary_to_playback():
    """Binary WebSocket messages go to playback_queue."""
    playback_q = asyncio.Queue()
    s = AudioStreamer("sid-1", asyncio.Queue(), playback_q)

    # Mock ws that yields one binary message then stops
    mock_ws = MagicMock()
    mock_ws.__aiter__ = lambda self: aiter_helper([b"audio_response"])

    await s._receive_loop(mock_ws)
    assert await playback_q.get() == b"audio_response"


@pytest.mark.asyncio
async def test_close_sets_stop():
    """close() sets the stop event."""
    s = AudioStreamer("sid-1", asyncio.Queue(), asyncio.Queue())
    s._ws = AsyncMock()
    await s.close()
    assert s._stop.is_set()


async def aiter_helper(items):
    for item in items:
        yield item
