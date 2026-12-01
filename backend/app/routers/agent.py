import json
import sys
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.auth import get_optional_user
from app.config import REPO_ROOT
from app.database import get_db
from app.models import User
from app.schemas import AgentChatRequest
from app.services.speech import transcribe_audio

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent.graph import run_agent_chat

router = APIRouter(prefix="/api/agent", tags=["agent"])


@router.post("/chat")
def agent_chat(
    payload: AgentChatRequest,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    return run_agent_chat(
        db=db,
        user=user,
        message=payload.message,
        language=payload.language,
        context=payload.context,
    )


@router.post("/chat/stream")
async def agent_chat_stream(
    payload: AgentChatRequest,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    result = run_agent_chat(
        db=db,
        user=user,
        message=payload.message,
        language=payload.language,
        context=payload.context,
    )

    async def event_gen():
        for tc in result["tool_calls"]:
            yield f"data: {json.dumps({'type': 'tool_call', 'tool': tc})}\n\n"
        words = result["reply"].split(" ")
        for idx in range(0, len(words), 4):
            chunk = " ".join(words[idx: idx + 4]) + (" " if idx + 4 < len(words) else "")
            yield f"data: {json.dumps({'type': 'token', 'content': chunk})}\n\n"
        yield f"data: {json.dumps({'type': 'done', 'result': result})}\n\n"

    return StreamingResponse(event_gen(), media_type="text/event-stream")


@router.post("/speech/stt")
async def speech_to_text(
    file: UploadFile = File(...),
    language: str = Form(default="en"),
):
    audio_bytes = await file.read()
    return await transcribe_audio(audio_bytes, language=language, filename=file.filename or "audio.webm")
