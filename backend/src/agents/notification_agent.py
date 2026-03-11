"""
Google ADK agent for Twilio notifications.

Dispatches clinical notifications via three channels based on priority:
  - medium          → WhatsApp message
  - moderate_high   → SMS text message
  - high            → Voice call

Called as a tool by Gemini Live when it infers a notification is needed.
"""
import logging

from google.adk.agents import Agent
from google.adk.tools import FunctionTool
from twilio.rest import Client as TwilioClient

from src.config import settings

logger = logging.getLogger(__name__)

NOTIFICATION_AGENT_SYSTEM_PROMPT = """You are a clinical notification dispatcher for Minerva.

You will receive a structured request containing:
- recipient_name: the contact's display name
- phone_number: E.164 phone number (e.g. +14155551234)
- message: the clinical message to send
- priority: one of "medium", "moderate_high", or "high"

Your decision rules:
- priority = "medium"        → call send_whatsapp_notification()
- priority = "moderate_high" → call send_sms_notification()
- priority = "high"          → call make_voice_call()

Call exactly one tool. Do not call multiple. Do not modify the message content.
After the tool responds, return the result as-is."""


def send_whatsapp_notification(
    phone_number: str,
    recipient_name: str,
    message: str,
) -> dict:
    """
    Send a WhatsApp message via Twilio. Use for medium-priority notifications.

    Args:
        phone_number: E.164 phone number of the recipient.
        recipient_name: Display name of the recipient.
        message: Clinical message to deliver.
    """
    client = TwilioClient(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
    try:
        msg = client.messages.create(
            from_=settings.TWILIO_WHATSAPP_FROM,
            to=f"whatsapp:{phone_number}",
            body=message,
        )
        logger.info("WhatsApp sent to %s (%s): %s", recipient_name, phone_number, msg.sid)
        return {"success": True, "channel": "whatsapp", "recipient": recipient_name, "sid": msg.sid}
    except Exception as e:
        logger.error("WhatsApp notification failed to %s: %s", phone_number, e)
        return {"success": False, "channel": "whatsapp", "error": str(e)}


def send_sms_notification(
    phone_number: str,
    recipient_name: str,
    message: str,
) -> dict:
    """
    Send an SMS text message via Twilio. Use for moderately high-priority notifications.

    Args:
        phone_number: E.164 phone number of the recipient.
        recipient_name: Display name of the recipient.
        message: Clinical message to deliver.
    """
    client = TwilioClient(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
    try:
        msg = client.messages.create(
            from_=settings.TWILIO_PHONE_FROM,
            to=phone_number,
            body=message,
        )
        logger.info("SMS sent to %s (%s): %s", recipient_name, phone_number, msg.sid)
        return {"success": True, "channel": "sms", "recipient": recipient_name, "sid": msg.sid}
    except Exception as e:
        logger.error("SMS notification failed to %s: %s", phone_number, e)
        return {"success": False, "channel": "sms", "error": str(e)}


def make_voice_call(
    phone_number: str,
    recipient_name: str,
    message: str,
) -> dict:
    """
    Place an outbound voice call via Twilio that reads the message aloud. Use for high-priority notifications.

    Args:
        phone_number: E.164 phone number of the recipient.
        recipient_name: Display name of the recipient.
        message: Clinical message to read aloud to the recipient.
    """
    client = TwilioClient(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
    twiml = (
        "<Response>"
        f"<Say voice='alice'>{message}</Say>"
        "<Pause length='1'/>"
        "<Say voice='alice'>This message was sent from the Minerva clinical assistant. Goodbye.</Say>"
        "</Response>"
    )
    try:
        call = client.calls.create(
            from_=settings.TWILIO_PHONE_FROM,
            to=phone_number,
            twiml=twiml,
        )
        logger.info("Voice call placed to %s (%s): %s", recipient_name, phone_number, call.sid)
        return {"success": True, "channel": "voice_call", "recipient": recipient_name, "sid": call.sid}
    except Exception as e:
        logger.error("Voice call failed to %s: %s", phone_number, e)
        return {"success": False, "channel": "voice_call", "error": str(e)}


notification_agent = Agent(
    model=settings.GEMINI_FLASH_MODEL,
    name="notification_agent",
    description="Dispatches clinical notifications via WhatsApp, SMS, or voice call based on priority.",
    instruction=NOTIFICATION_AGENT_SYSTEM_PROMPT,
    tools=[
        FunctionTool(send_whatsapp_notification),
        FunctionTool(send_sms_notification),
        FunctionTool(make_voice_call),
    ],
)
