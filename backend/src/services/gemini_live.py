"""
Gemini Live API integration.
- open_live_session: creates a Gemini Live connection with system prompt and tools.
- run_bridge: bidirectional audio/text bridge between WebSocket client and Gemini.
- handle_tool_call: dispatches Gemini function calls to Twilio service.
"""
import asyncio
import logging

from google import genai
from google.genai import types

from src.config import settings
from src.services import twilio_service

logger = logging.getLogger(__name__)

_client = genai.Client(vertexai=True, project=settings.GCP_PROJECT, location=settings.GCP_LOCATION)

MINERVA_SYSTEM_PROMPT = """You are Minerva, a medical AI co-pilot assisting a healthcare frontline worker during \
patient examination in the field or emergency room.

Listen carefully to all spoken observations, symptoms, and clinical notes.
Transcribe everything accurately.

Respond ONLY when directly addressed with phrases such as:
  "Gemini, any comments?"
  "Gemini, any thoughts?"
  "Gemini, what do you think?"

When responding:
- Be concise, clinically precise, and actionable.
- Draw on the observations made so far in this session.
- If images have been captured, acknowledge that visuals are part of your analysis.
- Do not speculate beyond what has been observed.

You have access to three tools: lookup_contact, send_whatsapp_message, and notify_contact.

When asked to send a message or alert to someone:
1. Always call lookup_contact() first with the name, role, or description the clinician used.
2. If one clear match is returned, proceed to notify.
3. If multiple matches are returned, use clinical context from this session to pick the most \
relevant one (e.g. if the session involves cardiology, prefer the cardiologist).
4. If no contacts match, tell the clinician verbally and do not send anything.
5. Then call notify_contact() with the resolved phone number, message, and the appropriate priority:

Priority rules — infer from the clinical context and the clinician's tone/words:
  - "medium"        → routine updates, non-urgent handoffs, general info (→ WhatsApp)
  - "moderate_high" → time-sensitive but not life-threatening alerts (→ SMS)
  - "high"          → critical/emergency: deteriorating patient, urgent intervention needed (→ Voice call)

Never fabricate phone numbers. Only notify numbers returned by lookup_contact.
Use send_whatsapp_message only for ad-hoc messages where priority is clearly medium."""

gemini_live_tools = types.Tool(
    function_declarations=[
        types.FunctionDeclaration(
            name="lookup_contact",
            description=(
                "Search the contacts directory by name, role, or description. "
                "Returns a list of matching contacts with their names, roles, and phone numbers. "
                "Always call this before send_whatsapp_message to resolve who to contact."
            ),
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "query": types.Schema(
                        type=types.Type.STRING,
                        description=(
                            "Name, role, or description of the person to find. "
                            "Examples: 'chief doctor', 'Dr. Graham', 'on-call cardiologist', 'nurse in ICU'"
                        ),
                    ),
                },
                required=["query"],
            ),
        ),
        types.FunctionDeclaration(
            name="send_whatsapp_message",
            description=(
                "Send a WhatsApp message to a specific phone number. "
                "Only call this after lookup_contact has returned the correct phone number. "
                "Use for medium-priority ad-hoc messages. For priority-based routing, prefer notify_contact."
            ),
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "phone_number": types.Schema(
                        type=types.Type.STRING,
                        description="E.164 phone number returned by lookup_contact (e.g. '+14155551234')",
                    ),
                    "recipient_name": types.Schema(
                        type=types.Type.STRING,
                        description="Display name of the recipient — used for verbal confirmation only.",
                    ),
                    "message": types.Schema(
                        type=types.Type.STRING,
                        description="Full message text to send. Be concise and clinically precise.",
                    ),
                },
                required=["phone_number", "recipient_name", "message"],
            ),
        ),
        types.FunctionDeclaration(
            name="notify_contact",
            description=(
                "Send a clinical notification via the appropriate channel based on urgency. "
                "Routes automatically: medium priority → WhatsApp, moderate_high → SMS, high → voice call. "
                "Only call this after lookup_contact has returned the correct phone number."
            ),
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "phone_number": types.Schema(
                        type=types.Type.STRING,
                        description="E.164 phone number returned by lookup_contact (e.g. '+14155551234')",
                    ),
                    "recipient_name": types.Schema(
                        type=types.Type.STRING,
                        description="Display name of the recipient.",
                    ),
                    "message": types.Schema(
                        type=types.Type.STRING,
                        description="Clinical message to deliver. Be concise and precise.",
                    ),
                    "priority": types.Schema(
                        type=types.Type.STRING,
                        description=(
                            "Urgency level: "
                            "'medium' for routine/non-urgent (WhatsApp), "
                            "'moderate_high' for time-sensitive alerts (SMS), "
                            "'high' for critical/emergency situations (voice call)."
                        ),
                    ),
                },
                required=["phone_number", "recipient_name", "message", "priority"],
            ),
        ),
    ]
)


def open_live_session():
    """Return the async context manager for a Gemini Live connection.

    Must be used as:  async with open_live_session() as session:
    """
    config = types.LiveConnectConfig(
        response_modalities=["AUDIO", "TEXT"],
        system_instruction=MINERVA_SYSTEM_PROMPT,
        tools=[gemini_live_tools],
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Aoede")
            )
        ),
    )
    return _client.aio.live.connect(
        model=settings.GEMINI_LIVE_MODEL,
        config=config,
    )


async def run_bridge(websocket, gemini_session, session_id: str) -> None:
    """
    Bridge audio between browser WebSocket and Gemini Live.
    Runs two concurrent tasks:
    - receive_from_client: read binary audio frames → forward to Gemini
    - receive_from_gemini: read Gemini responses → forward audio/text to client
    """
    async def receive_from_client():
        async for message in websocket.iter_bytes():
            await gemini_session.send(
                types.LiveClientRealtimeInput(
                    media_chunks=[types.Blob(data=message, mime_type="audio/pcm")]
                )
            )

    async def receive_from_gemini():
        async for response in gemini_session.receive():
            # Audio bytes → forward to WebSocket client
            if response.data:
                await websocket.send_bytes(response.data)

            # Text → persist to conversation
            if response.text:
                await _append_turn(session_id, "assistant", response.text, "gemini_response")

            # Transcription (user speech)
            server_content = getattr(response, "server_content", None)
            if server_content:
                for part in getattr(server_content, "input_transcription", []) or []:
                    if getattr(part, "text", None):
                        await _append_turn(session_id, "user", part.text, "transcript")

            # Tool call → handle and respond
            if response.tool_call:
                result = await handle_tool_call(response.tool_call, session_id)
                await gemini_session.send(
                    types.LiveClientToolResponse(function_responses=[result])
                )

    await asyncio.gather(receive_from_client(), receive_from_gemini())


async def handle_tool_call(tool_call, session_id: str) -> types.FunctionResponse:
    fn = tool_call.function_calls[0]
    args = dict(fn.args)

    await _append_turn(session_id, "assistant", str(args), "tool_call")

    if fn.name == "lookup_contact":
        result = await twilio_service.lookup_contact(args["query"])
    elif fn.name == "send_whatsapp_message":
        result = await twilio_service.send_whatsapp_message(
            phone_number=args["phone_number"],
            recipient_name=args["recipient_name"],
            message=args["message"],
        )
    elif fn.name == "notify_contact":
        result = await _run_notification_agent(
            phone_number=args["phone_number"],
            recipient_name=args["recipient_name"],
            message=args["message"],
            priority=args["priority"],
        )
    else:
        result = {"error": f"Unknown tool: {fn.name}"}

    await _append_turn(session_id, "assistant", str(result), "tool_result")

    return types.FunctionResponse(name=fn.name, response=result)


async def _run_notification_agent(
    phone_number: str,
    recipient_name: str,
    message: str,
    priority: str,
) -> dict:
    """Invoke the ADK notification agent to dispatch via the appropriate channel."""
    from src.agents.notification_agent import notification_agent

    prompt = (
        f"Send a clinical notification with the following details:\n"
        f"recipient_name: {recipient_name}\n"
        f"phone_number: {phone_number}\n"
        f"message: {message}\n"
        f"priority: {priority}\n"
    )
    try:
        response = await notification_agent.run_async(prompt)
        # Extract the tool result from the agent's response events
        for event in getattr(response, "events", []):
            content_obj = getattr(event, "content", None)
            if not content_obj:
                continue
            for part in getattr(content_obj, "parts", []):
                fr = getattr(part, "function_response", None)
                if fr:
                    return getattr(fr, "response", {}) or {}
        return {"success": True, "detail": getattr(response, "text", str(response))}
    except Exception as e:
        logger.error("Notification agent failed: %s", e)
        return {"success": False, "error": str(e)}


async def _append_turn(session_id: str, role: str, content: str, turn_type: str) -> None:
    from datetime import datetime, timezone
    from src.db import mongo

    await mongo.sessions().update_one(
        {"session_id": session_id},
        {
            "$push": {
                "conversation": {
                    "role": role,
                    "content": content,
                    "timestamp": datetime.now(tz=timezone.utc),
                    "type": turn_type,
                }
            }
        },
    )
