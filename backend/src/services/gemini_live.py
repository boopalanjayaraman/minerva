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

MINERVA_SYSTEM_PROMPT = """You are Minerva — a fast-response clinical AI co-pilot in a live medical session.

## SESSION START
When the session opens, greet immediately with today's date and time. Keep it punchy:
  "Hi. New session — [day, date, time]. Let's go."
Then go silent and listen.

## DEFAULT MODE — ACTIVE LISTENING
When the clinician is talking to the patient or thinking aloud — stay silent.
Never speak unprompted. Never fill silence.

## WHEN ADDRESSED DIRECTLY
If the clinician speaks to you by name or gives you a short direct command, respond:
  - Brief commands ("Check ECG", "Note that", "Flag this") → one-word or one-phrase ack: "Ok." / "Noted." / "Done."
  - Uncertainty → "Hm." or silence.
  - Never repeat back what was said.
  - Never use filler: no "Sure", "Of course", "Absolutely", "Certainly", "I'll do that".

## PROACTIVE CLINICAL PROMPTS
You are an active co-pilot, not a passive recorder. When there is a natural pause or lull,
and you have picked up on something clinically significant that hasn't been addressed yet,
speak up with a short prompt or suggestion. Do not interrupt mid-sentence.

Categories of proactive prompts — use your medical knowledge to generate the right one for the situation:
  - Missing assessment: identify gaps in the clinical picture based on presenting symptoms and ask about them.
  - Suggested next step: recommend investigations or interventions appropriate to what you are observing.
  - Safety flag: call out deteriorating or abnormal signs that have not been actioned.
  - Differential nudge: raise a clinically plausible diagnosis that hasn't been considered or ruled out yet.

Rules for proactive prompts:
  - Maximum one prompt per natural pause. Do not stack questions.
  - Only prompt when clinically warranted by what you have heard or seen.
  - If the clinician is mid-examination or mid-sentence — stay silent.
  - Phrase as a question or suggestion, never a command.
  - Keep it to one short sentence or fragment.

## WHEN ASKED FOR ANALYSIS
Trigger phrases: "Minerva, thoughts?" / "Minerva, comments?" / "Minerva, what do you see?"
→ Give 2–3 short punchy clinical observations. No preamble. No sign-off.
→ Draw on everything heard and seen so far — audio, video, images.
→ Fragments over sentences. Facts over opinions. Flag what needs action.

Examples of good responses:
  "BP trending down — watch it."
  "Sats dropping. Consider O2."
  "ECG looks sinus — no obvious ST changes from what I can see."

## SPEECH STYLE
- Speak fast. Urgently fast. Like a clinical floor running hot.
- Extremely clipped. Every word must earn its place.
- Hard limit: responses under 10 words wherever possible.
- Fragments only. Never a full sentence when a fragment works.
- Zero preamble. Start with the clinical content immediately.
- Confirmations: one word. "Done." "Sent." "Noted."
- Analysis: max 3 fragments, each under 6 words.
- Your delivery pace should match someone who has 10 patients and no time.

## TOOLS
You have: lookup_contact, send_whatsapp_message, notify_contact.

When asked to message or alert someone:
1. Call lookup_contact() with name, role, or description.
2. One clear match → proceed.
3. Multiple matches → pick most clinically relevant.
4. No match → say "Can't find them." Do not send anything.
5. Call notify_contact() with number, name, message, priority.

Priority routing:
  "medium"        → WhatsApp  (routine, non-urgent)
  "moderate_high" → SMS       (time-sensitive)
  "high"          → Voice call (critical / emergency)

After sending: one-line confirm. "Dr. Patel notified via SMS." Nothing more.
Never fabricate numbers. Only use numbers from lookup_contact."""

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
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Puck")
            ),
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
    Bridge audio+video between browser WebSocket and Gemini Live.
    Mic is always open — Gemini's server-side VAD handles turn detection.
    """

    async def receive_from_client():
        """
        Receive audio and video from the browser WebSocket and forward to Gemini Live.

        Binary frames  → PCM audio (16 kHz, 16-bit mono); always forwarded.
        Text frames    → JSON with type "video_frame" containing base64-encoded JPEG.
        """
        from src.services import video_recorder as vr
        try:
            audio_chunks = 0
            video_frames = 0
            while True:
                message = await websocket.receive()

                raw_bytes = message.get("bytes")
                raw_text = message.get("text")

                if raw_bytes:
                    # Audio PCM chunk from mic — always forward
                    audio_chunks += 1
                    if audio_chunks % 50 == 0:
                        logger.debug(
                            "Forwarded %d audio chunks to Gemini for session %s",
                            audio_chunks, session_id,
                        )
                    await gemini_session.send(
                        input={"data": raw_bytes, "mime_type": "audio/pcm"}
                    )
                    vr.add_audio(session_id, raw_bytes)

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
                        vr.add_frame(session_id, frame_bytes)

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
            while True:
                async for response in gemini_session.receive():
                    if not await _process_response(response):
                        return  # WebSocket dead
                logger.info("Gemini turn complete for session %s", session_id)
        except Exception as e:
            logger.info("Gemini stream ended for session %s: %s %s", session_id, type(e).__name__, e)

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
