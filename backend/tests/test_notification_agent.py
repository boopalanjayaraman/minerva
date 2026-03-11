"""
Integration tests for the Twilio notification agent.

Sends real messages via Twilio — set these env vars before running:

  TWILIO_ACCOUNT_SID        from Twilio console
  TWILIO_AUTH_TOKEN         from Twilio console
  TWILIO_WHATSAPP_FROM      e.g. whatsapp:+14155238886  (sandbox sender)
  TWILIO_PHONE_FROM         your Twilio E.164 number    (for SMS + voice)
  TEST_RECIPIENT_PHONE      your own E.164 number to receive messages

Run:
  pytest tests/test_notification_agent.py -v -s
"""

import os
import pytest

from src.config import settings

# ── env guards ────────────────────────────────────────────────────────────────

RECIPIENT = os.getenv("TEST_RECIPIENT_PHONE")
PHONE_FROM = settings.TWILIO_PHONE_FROM

pytestmark = pytest.mark.skipif(
    not RECIPIENT,
    reason="TEST_RECIPIENT_PHONE not set — export it to your own number (E.164)",
)

# ── import tools directly ─────────────────────────────────────────────────────
# google-adk @tool-decorated functions are still plain callables

from src.agents.notification_agent import (
    send_whatsapp_notification,
    send_sms_notification,
    make_voice_call,
)

# ── helpers ───────────────────────────────────────────────────────────────────

RECIPIENT_NAME = "Test Clinician"
WHATSAPP_MSG = (
    "[Minerva TEST] Medium priority notification. "
    "Patient vitals stable. Please review at next opportunity."
)
SMS_MSG = (
    "[Minerva TEST] Moderate-high priority alert. "
    "Patient BP elevated (160/100). Prompt review required."
)
CALL_MSG = (
    "This is a high priority alert from Minerva clinical assistant. "
    "Patient in bay 3 is showing signs of respiratory distress. "
    "Immediate attention required."
)


# ── Channel tests ─────────────────────────────────────────────────────────────

class TestWhatsApp:
    def test_send_whatsapp_notification(self):
        """Medium priority — should deliver a WhatsApp message."""
        result = send_whatsapp_notification(
            phone_number=RECIPIENT,
            recipient_name=RECIPIENT_NAME,
            message=WHATSAPP_MSG,
        )
        print(f"\n  >>> WhatsApp result: {result}")
        assert result["success"], f"WhatsApp failed: {result.get('error')}"
        assert result["channel"] == "whatsapp"
        assert "sid" in result
        print(f"  >>> SID: {result['sid']}")


class TestSMS:
    @pytest.mark.skipif(
        not PHONE_FROM,
        reason="TWILIO_PHONE_FROM not set — needed for SMS",
    )
    def test_send_sms_notification(self):
        """Moderate-high priority — should deliver an SMS."""
        result = send_sms_notification(
            phone_number=RECIPIENT,
            recipient_name=RECIPIENT_NAME,
            message=SMS_MSG,
        )
        print(f"\n  >>> SMS result: {result}")
        assert result["success"], f"SMS failed: {result.get('error')}"
        assert result["channel"] == "sms"
        assert "sid" in result
        print(f"  >>> SID: {result['sid']}")


class TestVoiceCall:
    @pytest.mark.skipif(
        not PHONE_FROM,
        reason="TWILIO_PHONE_FROM not set — needed for voice calls",
    )
    def test_make_voice_call(self):
        """High priority — should place an outbound voice call."""
        result = make_voice_call(
            phone_number=RECIPIENT,
            recipient_name=RECIPIENT_NAME,
            message=CALL_MSG,
        )
        print(f"\n  >>> Voice call result: {result}")
        assert result["success"], f"Voice call failed: {result.get('error')}"
        assert result["channel"] == "voice_call"
        assert "sid" in result
        print(f"  >>> SID: {result['sid']}")


# ── Priority routing via the ADK agent ───────────────────────────────────────

class TestAgentPriorityRouting:
    """Runs the full notification_agent end-to-end for each priority tier."""

    @pytest.fixture(scope="class")
    def agent_runner(self):
        import asyncio
        from src.agents.notification_agent import notification_agent

        async def run(priority: str, message: str) -> dict:
            prompt = (
                f"Send a clinical notification with the following details:\n"
                f"recipient_name: {RECIPIENT_NAME}\n"
                f"phone_number: {RECIPIENT}\n"
                f"message: {message}\n"
                f"priority: {priority}\n"
            )
            response = await notification_agent.run_async(prompt)
            # Extract tool result from agent events
            for event in getattr(response, "events", []):
                content = getattr(event, "content", None)
                if not content:
                    continue
                for part in getattr(content, "parts", []):
                    fr = getattr(part, "function_response", None)
                    if fr:
                        return getattr(fr, "response", {}) or {}
            return {"detail": getattr(response, "text", str(response))}

        return lambda priority, message: asyncio.get_event_loop().run_until_complete(
            run(priority, message)
        )

    def test_medium_priority_routes_to_whatsapp(self, agent_runner):
        result = agent_runner("medium", WHATSAPP_MSG)
        print(f"\n  >>> Agent medium result: {result}")
        assert result.get("success"), f"Agent WhatsApp failed: {result}"
        assert result.get("channel") == "whatsapp"

    @pytest.mark.skipif(not PHONE_FROM, reason="TWILIO_PHONE_FROM not set")
    def test_moderate_high_priority_routes_to_sms(self, agent_runner):
        result = agent_runner("moderate_high", SMS_MSG)
        print(f"\n  >>> Agent moderate_high result: {result}")
        assert result.get("success"), f"Agent SMS failed: {result}"
        assert result.get("channel") == "sms"

    @pytest.mark.skipif(not PHONE_FROM, reason="TWILIO_PHONE_FROM not set")
    def test_high_priority_routes_to_voice_call(self, agent_runner):
        result = agent_runner("high", CALL_MSG)
        print(f"\n  >>> Agent high result: {result}")
        assert result.get("success"), f"Agent voice call failed: {result}"
        assert result.get("channel") == "voice_call"
