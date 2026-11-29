"""POST /chat: SSE stream. Events: "token" {text} (small chunks of the checked answer), then "final" ChatFinal.

The whole answer is computed first (so the number guard and the citation rules can check it), then streamed.
Every turn is saved in chat_log (who, question, answer, labels, sources).
"""
import asyncio
import json
import logging
import re
from collections.abc import AsyncIterator
from typing import Literal, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

from agent.graph import run_chat
from app.auth import current_user
from app.db import new_session
from app.models import ChatLog, User

log = logging.getLogger(__name__)
router = APIRouter()
_CHUNK = re.compile(r"\S+\s*|\s+")


class HistoryItem(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    history: list[HistoryItem] = Field(default_factory=list, max_length=20)
    lang: Optional[Literal["fr", "ar", "tn", "en"]] = None


def save_log(user_id: int, question: str, result: dict) -> Optional[int]:
    try:
        with new_session() as db:
            row = ChatLog(user_id=user_id, question=question, answer=result["message"], lang=result["lang"][:8],
                          labels=result["labels"], sources=result["sources"], success=result["success"])
            db.add(row)
            db.commit()
            return row.id
    except Exception:
        log.exception("chat log failed")
        return None


async def _stream(body: ChatIn, user: User) -> AsyncIterator[dict]:
    history = [h.model_dump() for h in body.history]
    result = await run_chat(body.message, history, {"id": user.id, "role": user.role.value}, body.lang)
    log_id = await asyncio.to_thread(save_log, user.id, body.message, result)
    for piece in _CHUNK.findall(result["message"]):
        yield {"event": "token", "data": json.dumps({"text": piece}, ensure_ascii=False)}
        await asyncio.sleep(0.01)
    final = {**{k: result[k] for k in ("message", "lang", "script", "labels", "sources")}, "log_id": log_id}
    yield {"event": "final", "data": json.dumps(final, ensure_ascii=False)}


@router.post("/chat")
async def chat(body: ChatIn, user: User = Depends(current_user)) -> EventSourceResponse:
    return EventSourceResponse(_stream(body, user))
