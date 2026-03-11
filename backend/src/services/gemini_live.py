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

You have access to two tools: lookup_contact and send_whatsapp_message.

When asked to send a message to someone:
1. Always call lookup_contact() first with the name, role, or description the clinician used.
2. If one clear match is returned, proceed to send.
3. If multiple matches are returned, use clinical context from this session to pick the most \
relevant one (e.g. if the session involves cardiology, prefer the cardiologist).
4. If no contacts match, tell the clinician verbally and do not send anything.
5. Then call send_whatsapp_message() with the resolved phone number and a concise message \
summarising the clinical situation.
Never fabricate phone numbers. Only send to numbers returned by lookup_contact."""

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
    ]
)


async def open_live_session(session_id: str):
    """Open a new Gemini Live session with Minerva config."""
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
    session = await _client.aio.live.connect(
        model=settings.GEMINI_LIVE_MODEL,
        config=config,
    )
    return session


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
    else:
        result = {"error": f"Unknown tool: {fn.name}"}

    await _append_turn(session_id, "assistant", str(result), "tool_result")

    return types.FunctionResponse(name=fn.name, response=result)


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
