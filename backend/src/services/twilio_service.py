"""
Twilio WhatsApp service.
Two functions — one per Gemini tool:
  - lookup_contact: search contacts directory
  - send_whatsapp_message: send via Twilio API
"""
import logging

from twilio.rest import Client as TwilioClient

from src.config import settings
from src.db import mongo

logger = logging.getLogger(__name__)


async def lookup_contact(query: str) -> dict:
    """
    Tool: lookup_contact
    Search contacts by name, role, or notes (case-insensitive regex).
    Returns up to 5 matches so Gemini can reason about the best one.
    """
    cursor = mongo.contacts().find(
        {
            "$or": [
                {"name": {"$regex": query, "$options": "i"}},
                {"role": {"$regex": query, "$options": "i"}},
                {"notes": {"$regex": query, "$options": "i"}},
            ]
        }
    ).limit(5)

    contacts = await cursor.to_list(length=5)

    if not contacts:
        return {
            "found": False,
            "matches": [],
            "message": f"No contacts found matching '{query}'",
        }

    return {
        "found": True,
        "matches": [
            {
                "name": c["name"],
                "role": c["role"],
                "phone_number": c["whatsapp_number"],
                "notes": c.get("notes", ""),
            }
            for c in contacts
        ],
    }


async def send_sms(
    phone_number: str,
    recipient_name: str,
    message: str,
) -> dict:
    """
    Tool: send_sms
    Send an SMS text message via Twilio to a specific E.164 phone number.
    """
    client = TwilioClient(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
    try:
        msg = client.messages.create(
            from_=settings.TWILIO_PHONE_FROM,
            to=phone_number,
            body=message,
        )
        logger.info("SMS sent to %s (%s): %s", recipient_name, phone_number, msg.sid)
        return {"success": True, "recipient": recipient_name, "message_sid": msg.sid}
    except Exception as e:
        logger.error("SMS send failed to %s: %s", phone_number, e)
        return {"success": False, "error": str(e)}


async def make_voice_call(
    phone_number: str,
    recipient_name: str,
    message: str,
) -> dict:
    """
    Tool: make_voice_call
    Place an outbound voice call via Twilio that reads the message aloud using TwiML <Say>.
    """
    client = TwilioClient(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
    twiml = (
        f"<Response>"
        f"<Say voice='alice'>{message}</Say>"
        f"<Pause length='1'/>"
        f"<Say voice='alice'>This message was sent from Minerva clinical assistant. Goodbye.</Say>"
        f"</Response>"
    )
    try:
        call = client.calls.create(
            from_=settings.TWILIO_PHONE_FROM,
            to=phone_number,
            twiml=twiml,
        )
        logger.info("Voice call placed to %s (%s): %s", recipient_name, phone_number, call.sid)
        return {"success": True, "recipient": recipient_name, "call_sid": call.sid}
    except Exception as e:
        logger.error("Voice call failed to %s: %s", phone_number, e)
        return {"success": False, "error": str(e)}


async def send_whatsapp_message(
    phone_number: str,
    recipient_name: str,
    message: str,
) -> dict:
    """
    Tool: send_whatsapp_message
    Send a WhatsApp message via Twilio to a specific E.164 phone number.
    phone_number must have been returned by lookup_contact — never fabricated.
    """
    client = TwilioClient(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
    try:
        msg = client.messages.create(
            from_=settings.TWILIO_WHATSAPP_FROM,
            to=f"whatsapp:{phone_number}",
            body=message,
        )
        logger.info("WhatsApp message sent to %s (%s): %s", recipient_name, phone_number, msg.sid)
        return {"success": True, "recipient": recipient_name, "message_sid": msg.sid}
    except Exception as e:
        logger.error("WhatsApp send failed to %s: %s", phone_number, e)
        return {"success": False, "error": str(e)}
