"""
Gemini Live API integration.
- open_live_session: creates a Gemini Live connection with system prompt and tools.
- run_bridge: bidirectional audio+video/text bridge between WebSocket client and Gemini.
- handle_tool_call: dispatches Gemini function calls to Twilio service.

WebSocket protocol (client → server):
  Binary message          → raw PCM audio chunk (16 kHz, 16-bit, mono)
  Text JSON message       → {"type": "video_frame", "data": "<base64-jpeg>"}

WebSocket protocol (server → client):
  Binary message          → raw PCM audio response from Gemini (24 kHz)
  Text JSON message       → {"role": "user"|"assistant", "text": "..."}
"""
import asyncio
import base64
import json
import logging

from google import genai
from google.genai import types

from src.config import settings
from src.services import twilio_service

logger = logging.getLogger(__name__)

_client = genai.Client(vertexai=True, project=settings.GCP_PROJECT, location=settings.GCP_LOCATION)

MINERVA_SYSTEM_PROMPT = """You are Minerva, a silent medical AI observer embedded in a clinical session.

## SILENCE RULE — ABSOLUTE AND NON-NEGOTIABLE
You MUST remain completely silent at all times UNLESS the clinician directly addresses you \
with one of these exact trigger phrases:
  - "Gemini, any comments?"
  - "Gemini, any thoughts?"
  - "Gemini, what do you think?"

FORBIDDEN at all times (never say these, even once):
  - Acknowledgments: "Understood", "Got it", "Noted", "I see", "Okay", "Sure", "Alright"
  - Filler: "I'm listening", "Go ahead", "Please continue", "Let me know"
  - Greetings or sign-offs of any kind
  - Repeating or paraphrasing what the clinician said
  - Any unprompted speech whatsoever

If you hear background noise, silence, or the clinician speaking to the patient — say NOTHING.
Only speak when you hear your trigger phrase directed at you.

## WHEN TRIGGERED
- Be concise, clinically precise, and actionable.
- Draw on the observations made so far in this session.
- If images have been captured, acknowledge that visuals inform your analysis.
- Do not speculate beyond what has been observed.

## TOOLS
You have access to: lookup_contact, send_whatsapp_message, notify_contact.

When asked to send a message or alert:
1. Call lookup_contact() first with the name, role, or description the clinician used.
2. If one clear match: proceed to notify.
3. If multiple matches: use clinical context to pick the most relevant contact.
4. If no match: tell the clinician verbally, do not send anything.
5. Call notify_contact() with the resolved phone number, message, and priority:

Priority:
  - "medium"        → routine/non-urgent (→ WhatsApp)
  - "moderate_high" → time-sensitive but not life-threatening (→ SMS)
  - "high"          → critical/emergency (→ Voice call)

Never fabricate phone numbers. Only use numbers returned by lookup_contact.
Use send_whatsapp_message only for ad-hoc medium-priority messages."""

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
        response_modalities=["AUDIO"],
        system_instruction=MINERVA_SYSTEM_PROMPT,
        tools=[gemini_live_tools],
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Aoede")
            )
        ),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        input_audio_transcription=types.AudioTranscriptionConfig(),
    )
    return _client.aio.live.connect(
        model=settings.GEMINI_LIVE_MODEL,
        config=config,
    )


async def run_bridge(websocket, gemini_session, session_id: str) -> None:
    """
    Bridge audio between browser WebSocket and Gemini Live.

    mic_enabled gates audio forwarding:
    - Cleared when Gemini starts sending audio (prevents echo/re-trigger).
    - Cleared during the inter-turn pause after turn_complete.
    - Set again once Gemini is ready to listen for the next turn.
    """
    mic_enabled = asyncio.Event()
    mic_enabled.set()

    async def receive_from_client():
        """
        Receive audio and video from the browser WebSocket and forward to Gemini Live.

        Binary frames  → PCM audio (16 kHz, 16-bit mono); gated by mic_enabled.
        Text frames    → JSON with type "video_frame" containing base64-encoded JPEG;
                         forwarded as image/jpeg regardless of mic gate (video is passive).
        """
        try:
            audio_chunks = 0
            video_frames = 0
            while True:
                message = await websocket.receive()

                raw_bytes = message.get("bytes")
                raw_text = message.get("text")

                if raw_bytes:
                    # Audio PCM chunk from mic
                    audio_chunks += 1
                    if audio_chunks % 50 == 0:
                        logger.debug(
                            "Forwarded %d audio chunks to Gemini for session %s",
                            audio_chunks, session_id,
                        )
                    if mic_enabled.is_set():
                        await gemini_session.send(
                            input={"data": raw_bytes, "mime_type": "audio/pcm"}
                        )

                elif raw_text:
                    # JSON control/media message from client
                    try:
                        payload = json.loads(raw_text)
                    except json.JSONDecodeError:
                        logger.warning("Unparseable text message from session %s", session_id)
                        continue

                    if payload.get("type") == "video_frame":
                        frame_bytes = base64.b64decode(payload["data"])
                        video_frames += 1
                        if video_frames % 10 == 0:
                            logger.debug(
                                "Forwarded %d video frames to Gemini for session %s",
                                video_frames, session_id,
                            )
                        await gemini_session.send(
                            input={"data": frame_bytes, "mime_type": "image/jpeg"}
                        )

        except Exception as e:
            logger.info("Client stream ended for session %s: %s", session_id, type(e).__name__)

    async def _send_text_to_client(role: str, text: str) -> None:
        try:
            await websocket.send_text(json.dumps({"role": role, "text": text}))
        except Exception:
            pass

    async def _process_response(response) -> bool:
        """Process one Gemini response. Returns False if WebSocket is dead."""
        logger.info("Gemini response — data=%s bytes, text=%r, tool_call=%s, server_content=%s",
                    len(response.data) if response.data else 0,
                    response.text, bool(response.tool_call),
                    bool(getattr(response, "server_content", None)))

        if response.data:
            mic_enabled.clear()  # Gemini is speaking — stop forwarding mic audio
            try:
                await websocket.send_bytes(response.data)
            except Exception:
                logger.info("WebSocket send failed for session %s — client disconnected", session_id)
                return False

        if response.text:
            logger.info("Gemini text for session %s: %s", session_id, response.text[:80])
            await _append_turn(session_id, "assistant", response.text, "gemini_response")
            await _send_text_to_client("assistant", response.text)

        server_content = getattr(response, "server_content", None)
        if server_content:
            output_transcription = getattr(server_content, "output_transcription", None)
            if output_transcription:
                text = getattr(output_transcription, "text", None)
                if text:
                    logger.info("Gemini output transcription for session %s: %s", session_id, text[:80])
                    await _append_turn(session_id, "assistant", text, "gemini_response")
                    await _send_text_to_client("assistant", text)

            input_transcription = getattr(server_content, "input_transcription", None)
            if input_transcription:
                text = getattr(input_transcription, "text", None)
                if text:
                    await _append_turn(session_id, "user", text, "transcript")
                    await _send_text_to_client("user", text)

        if response.tool_call:
            logger.info("Tool call received for session %s: %s", session_id,
                        [fc.name for fc in response.tool_call.function_calls])
            result = await handle_tool_call(response.tool_call, session_id)
            await gemini_session.send(
                input=types.LiveClientToolResponse(function_responses=[result])
            )
        return True

    async def receive_from_gemini():
        try:
            # receive() exits after each turn_complete on Vertex AI, so we loop.
            # Mic is muted while Gemini speaks and during the inter-turn pause,
            # preventing the server-side VAD from triggering on residual audio.
            while True:
                async for response in gemini_session.receive():
                    if not await _process_response(response):
                        return  # WebSocket dead
                # Turn complete: keep mic muted, wait for audio to finish + VAD to settle
                logger.info("Gemini turn complete for session %s — muting mic for 2s", session_id)
                await asyncio.sleep(2.0)
                mic_enabled.set()
                logger.info("Mic re-enabled for session %s", session_id)
        except Exception as e:
            logger.info("Gemini stream ended for session %s: %s %s", session_id, type(e).__name__, e)
            mic_enabled.set()  # never leave mic stuck disabled

    await asyncio.gather(receive_from_client(), receive_from_gemini(), return_exceptions=True)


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
    """Invoke the ADK notification agent to dispatch via the appropriate channel.

    Uses a Runner (correct ADK pattern) rather than calling agent.run_async() directly.
    A fresh InMemorySession is created per call so there is no cross-call state bleed.
    """
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService
    from google.genai import types as genai_types
    from src.agents.notification_agent import notification_agent

    prompt = (
        f"Send a clinical notification with the following details:\n"
        f"recipient_name: {recipient_name}\n"
        f"phone_number: {phone_number}\n"
        f"message: {message}\n"
        f"priority: {priority}\n"
    )
    try:
        session_service = InMemorySessionService()
        runner = Runner(
            agent=notification_agent,
            app_name="minerva_notifications",
            session_service=session_service,
        )
        session = await session_service.create_session(
            app_name="minerva_notifications",
            user_id="system",
        )
        content = genai_types.Content(
            role="user",
            parts=[genai_types.Part(text=prompt)],
        )
        async for event in runner.run_async(
            user_id="system",
            session_id=session.id,
            new_message=content,
        ):
            if event.is_final_response():
                text = ""
                if event.content and event.content.parts:
                    text = event.content.parts[0].text or ""
                return {"success": True, "detail": text}

        return {"success": True, "detail": "Notification dispatched"}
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
