from typing import Optional
import httpx
from config import BACKEND_HTTP_URL, API_KEY

START_URL = f"{BACKEND_HTTP_URL}/api/sessions/start"
END_URL   = f"{BACKEND_HTTP_URL}/api/sessions/{{session_id}}/end"

HEADERS = {"X-API-Key": API_KEY, "Content-Type": "application/json"}


class SessionManager:
    def __init__(self):
        self.status: str = "idle"
        self.session_id: Optional[str] = None
        self.session_type: Optional[str] = None  # "clinical" or "quick_consult"

    def is_active(self) -> bool:
        return self.status == "active"

    def is_clinical(self) -> bool:
        return self.session_type == "clinical"

    def is_quick_consult(self) -> bool:
        return self.session_type == "quick_consult"

    def get_session_id(self) -> Optional[str]:
        return self.session_id

    def set_status(self, status: str) -> None:
        self.status = status
        print(f"[session] Status → {status}")

    async def start_session(self, session_type: str = "clinical") -> Optional[str]:
        """POST /api/sessions/start?session_type=... Returns session_id or None on failure."""
        self.set_status("starting")
        self.session_type = session_type
        try:
            url = f"{START_URL}?session_type={session_type}"
            async with httpx.AsyncClient(timeout=10.0) as client:
                r = await client.post(url, headers=HEADERS)
            r.raise_for_status()
            data = r.json()
            self.session_id = data["session_id"]
            self.set_status("active")
            print(f"[session] Started ({session_type}): {self.session_id}")
            return self.session_id
        except Exception as e:
            print(f"[session] Start failed: {e}")
            self.session_type = None
            self.set_status("idle")
            return None

    async def end_session(self) -> bool:
        """POST /api/sessions/{id}/end. Returns True on success."""
        if not self.session_id:
            return False
        self.set_status("ending")
        try:
            url = END_URL.format(session_id=self.session_id)
            async with httpx.AsyncClient(timeout=30.0) as client:
                r = await client.post(url, headers=HEADERS)
            r.raise_for_status()
            print(f"[session] Ended: {self.session_id}")
            return True
        except Exception as e:
            print(f"[session] End failed: {e}")
            return False
        finally:
            self.session_id = None
            self.session_type = None
            self.set_status("idle")
