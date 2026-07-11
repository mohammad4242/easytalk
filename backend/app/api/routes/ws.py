import json
import uuid
from datetime import datetime, timezone

import httpx
from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from fastapi import status as http_status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audio import pcm_to_wav_bytes, save_audio_file
from app.core.conversation_session import ConversationSession
from app.core.llm_client import ChatTurn, get_llm_reply
from app.core.prompts import build_opening_instruction, build_system_prompt
from app.core.stt_client import transcribe
from app.core.tts_client import synthesize
from app.db.session import async_session_factory
from app.models.conversation import Conversation, Level
from app.models.message import Message, Role

router = APIRouter()


async def _send_json(websocket: WebSocket, payload: dict) -> None:
    await websocket.send_text(json.dumps(payload))


async def _send_text_and_audio(
    websocket: WebSocket, msg_type: str, text: str, message_id: uuid.UUID, wav_bytes: bytes
) -> None:
    await _send_json(websocket, {"type": msg_type, "text": text, "message_id": str(message_id)})
    await websocket.send_bytes(wav_bytes)


async def _save_message(
    db: AsyncSession, conversation_id: uuid.UUID, role: Role, text: str, audio_path: str | None = None
) -> Message:
    message = Message(conversation_id=conversation_id, role=role, text=text, audio_path=audio_path)
    db.add(message)
    await db.commit()
    await db.refresh(message)
    return message


async def _generate_and_send_reply(
    websocket: WebSocket, session: ConversationSession, msg_type: str
) -> None:
    """Calls the LLM, persists the assistant message, synthesizes + caches
    audio, and sends both to the client. Shared by the opening line and
    every subsequent turn.

    Errors from any downstream service (LLM/TTS down or erroring) are caught
    here and turned into a recoverable {"type": "error"} message instead of
    crashing the WebSocket - see AGENTS.md "Error recovery" gap.
    """
    system_prompt = build_system_prompt(session.level, session.scenario)

    try:
        reply_text = await get_llm_reply(session.user, system_prompt, session.history)
    except HTTPException as e:
        await _send_json(websocket, {"type": "error", "message": e.detail})
        return
    except httpx.HTTPError:
        await _send_json(
            websocket, {"type": "error", "message": "The AI tutor is unavailable right now. Please try again."}
        )
        return

    async with async_session_factory() as db:
        message = await _save_message(db, session.conversation_id, Role.assistant, reply_text)

    try:
        wav_bytes = await synthesize(reply_text)
    except httpx.HTTPError:
        # Text still made it to the client/DB even if voice synthesis failed -
        # degrade gracefully rather than losing the whole turn.
        session.add_turn("assistant", reply_text)
        await _send_json(websocket, {"type": msg_type, "text": reply_text, "message_id": str(message.id)})
        await _send_json(
            websocket, {"type": "error", "message": "Voice synthesis failed - showing text only."}
        )
        return

    audio_path = save_audio_file(str(session.conversation_id), str(message.id), wav_bytes)

    async with async_session_factory() as db:
        result = await db.execute(select(Message).where(Message.id == message.id))
        db_message = result.scalar_one()
        db_message.audio_path = audio_path
        await db.commit()

    session.add_turn("assistant", reply_text)
    await _send_text_and_audio(websocket, msg_type, reply_text, message.id, wav_bytes)


async def _handle_start(websocket: WebSocket, user, data: dict) -> ConversationSession | None:
    try:
        level = Level(data["level"])
        scenario = str(data["scenario"]).strip()
    except (KeyError, ValueError):
        await _send_json(websocket, {"type": "error", "message": "Invalid level or scenario"})
        return None

    if not scenario:
        await _send_json(websocket, {"type": "error", "message": "Scenario cannot be empty"})
        return None

    if user.llm_provider is None or user.encrypted_api_key is None:
        await _send_json(
            websocket,
            {
                "type": "error",
                "message": "No LLM API key set. Add your Groq or Gemini API key in Settings first.",
            },
        )
        return None

    async with async_session_factory() as db:
        conversation = Conversation(user_id=user.id, level=level, scenario=scenario)
        db.add(conversation)
        await db.commit()
        await db.refresh(conversation)

    session = ConversationSession(
        user=user, conversation_id=conversation.id, level=level, scenario=scenario
    )
    session.add_turn("user", build_opening_instruction())

    await _generate_and_send_reply(websocket, session, "opening")
    return session


async def _handle_end_utterance(websocket: WebSocket, session: ConversationSession) -> None:
    if not session.has_audio():
        await _send_json(websocket, {"type": "error", "message": "No audio received"})
        return

    pcm_bytes = session.take_audio()
    wav_bytes = pcm_to_wav_bytes(pcm_bytes)

    try:
        transcript = await transcribe(wav_bytes)
    except httpx.HTTPError:
        await _send_json(
            websocket,
            {"type": "error", "message": "Speech recognition is unavailable right now. Please try again."},
        )
        return

    if not transcript.strip():
        await _send_json(
            websocket, {"type": "error", "message": "Didn't catch that - please try again"}
        )
        return

    async with async_session_factory() as db:
        await _save_message(db, session.conversation_id, Role.user, transcript)

    await _send_json(websocket, {"type": "transcript", "text": transcript})

    session.add_turn("user", transcript)
    await _generate_and_send_reply(websocket, session, "assistant_text")


async def _handle_user_text(websocket: WebSocket, session: ConversationSession, data: dict) -> None:
    text = str(data.get("text", "")).strip()
    if not text:
        await _send_json(websocket, {"type": "error", "message": "Text cannot be empty"})
        return

    async with async_session_factory() as db:
        await _save_message(db, session.conversation_id, Role.user, text)

    session.add_turn("user", text)
    await _generate_and_send_reply(websocket, session, "assistant_text")


async def _handle_replay(websocket: WebSocket, session: ConversationSession, data: dict) -> None:
    from app.core.audio import load_audio_file

    try:
        message_id = uuid.UUID(data["message_id"])
    except (KeyError, ValueError):
        await _send_json(websocket, {"type": "error", "message": "Invalid message_id"})
        return

    async with async_session_factory() as db:
        result = await db.execute(
            select(Message).where(
                Message.id == message_id, Message.conversation_id == session.conversation_id
            )
        )
        message = result.scalar_one_or_none()

    if message is None or message.audio_path is None:
        await _send_json(websocket, {"type": "error", "message": "No cached audio for that message"})
        return

    wav_bytes = load_audio_file(message.audio_path)
    await _send_text_and_audio(websocket, "replay_audio", message.text, message.id, wav_bytes)


async def _handle_stop(session: ConversationSession) -> None:
    async with async_session_factory() as db:
        result = await db.execute(
            select(Conversation).where(Conversation.id == session.conversation_id)
        )
        conversation = result.scalar_one_or_none()
        if conversation is not None and conversation.ended_at is None:
            conversation.ended_at = datetime.now(timezone.utc)
            await db.commit()


@router.websocket("/conversation")
async def conversation_ws(websocket: WebSocket):
    from app.api.deps import get_user_from_token

    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=4401, reason="missing token")
        return

    async with async_session_factory() as db:
        user = await get_user_from_token(token, db)

    if user is None:
        await websocket.close(code=4401, reason="invalid token")
        return

    await websocket.accept()

    session: ConversationSession | None = None

    try:
        while True:
            raw = await websocket.receive()

            if raw["type"] == "websocket.disconnect":
                break

            if raw.get("text") is not None:
                try:
                    data = json.loads(raw["text"])
                    msg_type = data.get("type")
                except json.JSONDecodeError:
                    await _send_json(websocket, {"type": "error", "message": "Invalid JSON"})
                    continue

                try:
                    if msg_type == "start":
                        if session is not None:
                            await _send_json(
                                websocket, {"type": "error", "message": "Conversation already started"}
                            )
                            continue
                        session = await _handle_start(websocket, user, data)

                    elif session is None:
                        await _send_json(
                            websocket, {"type": "error", "message": "Send 'start' first"}
                        )

                    elif msg_type == "end_utterance":
                        await _handle_end_utterance(websocket, session)

                    elif msg_type == "user_text":
                        await _handle_user_text(websocket, session, data)

                    elif msg_type == "replay":
                        await _handle_replay(websocket, session, data)

                    elif msg_type == "stop":
                        await _handle_stop(session)
                        await websocket.close(code=http_status.WS_1000_NORMAL_CLOSURE)
                        return

                    else:
                        await _send_json(
                            websocket,
                            {"type": "error", "message": f"Unknown message type: {msg_type}"},
                        )
                except WebSocketDisconnect:
                    raise
                except Exception as e:
                    # Last-resort safety net: an unexpected bug in one turn
                    # must not kill the whole connection (AGENTS.md "Error
                    # recovery" gap).
                    print(f"ws: unexpected error handling '{msg_type}': {e!r}")
                    await _send_json(
                        websocket,
                        {"type": "error", "message": "Something went wrong processing that. Please try again."},
                    )

            elif raw.get("bytes") is not None:
                if session is None:
                    await _send_json(
                        websocket, {"type": "error", "message": "Send 'start' before audio"}
                    )
                    continue

                accepted = session.append_audio(raw["bytes"])
                if not accepted and not session.overflow_warned:
                    session.overflow_warned = True
                    await _send_json(
                        websocket,
                        {
                            "type": "error",
                            "message": "Audio buffer full - release the talk button to process.",
                        },
                    )

    except WebSocketDisconnect:
        pass
    finally:
        if session is not None:
            await _handle_stop(session)
