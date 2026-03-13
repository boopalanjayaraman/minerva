import asyncio
import json
from typing import Optional

import websockets
import websockets.exceptions

from config import BACKEND_WS_URL, API_KEY, WS_RECONNECT_DELAY, WS_MAX_RECONNECTS

WS_URL_TEMPLATE = f"{BACKEND_WS_URL}/ws/session/{{session_id}}?api_key={API_KEY}"


class AudioStreamer:
    """
    Manages the WebSocket connection for the duration of an active session.
    - Send task: drains mic_audio_queue → sends binary PCM over WebSocket.
    - Video task (clinical only): drains video_frame_queue → sends JSON text frames.
    - Receive task: receives binary audio from backend → puts into playback_queue.
    - Auto-reconnects up to WS_MAX_RECONNECTS on disconnect.
    """

    def __init__(
        self,
        session_id: str,
        mic_audio_queue: asyncio.Queue,
        playback_queue: asyncio.Queue,
        video_frame_queue: Optional[asyncio.Queue] = None,
    ):
        self.session_id = session_id
        self.mic_audio_queue = mic_audio_queue
        self.playback_queue = playback_queue
        self.video_frame_queue = video_frame_queue
        self._ws: Optional[websockets.WebSocketClientProtocol] = None
        self._stop = asyncio.Event()

    async def run(self) -> None:
        url = WS_URL_TEMPLATE.format(session_id=self.session_id)
        reconnect_count = 0

        while not self._stop.is_set() and reconnect_count <= WS_MAX_RECONNECTS:
            try:
                async with websockets.connect(url) as ws:
                    self._ws = ws
                    reconnect_count = 0
                    print(f"[ws]      Connected to {url}")
                    tasks = [
                        self._send_loop(ws),
                        self._receive_loop(ws),
                    ]
                    if self.video_frame_queue is not None:
                        tasks.append(self._video_send_loop(ws))
                    await asyncio.gather(*tasks)
            except (websockets.exceptions.ConnectionClosed, OSError) as e:
                if self._stop.is_set():
                    break
                reconnect_count += 1
                print(f"[ws]      Disconnected ({e}). Reconnect {reconnect_count}/{WS_MAX_RECONNECTS}...")
                await asyncio.sleep(WS_RECONNECT_DELAY)

        self._ws = None
        if reconnect_count > WS_MAX_RECONNECTS:
            print("[ws]      Max reconnects reached — giving up.")

    async def _send_loop(self, ws) -> None:
        """Drain mic_audio_queue and send binary PCM frames."""
        print("[mic]     Streaming audio...")
        while not self._stop.is_set():
            try:
                chunk = await asyncio.wait_for(self.mic_audio_queue.get(), timeout=0.5)
                await ws.send(chunk)
            except asyncio.TimeoutError:
                continue

    async def _video_send_loop(self, ws) -> None:
        """Drain video_frame_queue and send base64 JPEG frames as JSON text."""
        print("[video]   Streaming video frames...")
        while not self._stop.is_set():
            try:
                b64_data = await asyncio.wait_for(self.video_frame_queue.get(), timeout=1.0)
                await ws.send(json.dumps({"type": "video_frame", "data": b64_data}))
            except asyncio.TimeoutError:
                continue

    async def _receive_loop(self, ws) -> None:
        """Receive messages from backend. Binary → playback queue. Text → log."""
        async for message in ws:
            if isinstance(message, bytes):
                await self.playback_queue.put(message)
            elif isinstance(message, str):
                print(f"[transcript] {message}")

    async def close(self) -> None:
        self._stop.set()
        if self._ws:
            await self._ws.close()
        print("[ws]      Closed.")
