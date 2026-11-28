from __future__ import annotations

import json
import queue
import threading
from typing import Any, Literal

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_principal
from app.api.responses import ok
from app.core.db import get_db
from app.core.errors import AppError
from app.core.logging import logger
from app.services import (
    agent_history_service,
    agent_metrics_service,
    agent_route_service,
    agent_service,
)
from app.services.permission_service import Principal

router = APIRouter(prefix="/agent", tags=["agent"])

TOKEN_CHUNK = 40


class ChatIn(BaseModel):
    session_id: str | None = Field(default=None, max_length=64)
    message: str | None = Field(default=None, max_length=2000)
    confirm_token: str | None = Field(default=None, max_length=64)
    cancel: bool = False


class FeedbackIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=64)
    rating: Literal[-1, 1]
    question: str | None = Field(default=None, max_length=2000)
    answer: str | None = Field(default=None, max_length=20000)
    reason: str | None = Field(default=None, max_length=32)
    comment: str | None = Field(default=None, max_length=500)


class RouteKeywordsIn(BaseModel):
    domain: str = Field(min_length=1, max_length=32)
    keywords: list[str] = Field(default_factory=list)


def _events(data: dict[str, Any]) -> list[dict[str, Any]]:
    answer = data.get("answer") or ""
    events: list[dict[str, Any]] = [
        {
            "type": "start",
            "session_id": data.get("session_id"),
            "intent": data.get("intent"),
        }
    ]
    for offset in range(0, len(answer), TOKEN_CHUNK):
        events.append({"type": "token", "content": answer[offset : offset + TOKEN_CHUNK]})
    events.append({"type": "result", **data})
    return events


def _format_event(event: dict[str, Any]) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False, default=str)}\n\n"


def _progress_stream(
    payload: ChatIn,
    db: Session,
    principal: Principal,
):
    """在独立线程里跑编排，主生成器边收边推，工具执行前先给用户一条进度提示。"""
    channel: queue.Queue[dict[str, Any]] = queue.Queue()
    finished = threading.Event()

    def on_progress(text: str) -> None:
        channel.put({"type": "progress", "content": text})

    def worker() -> None:
        try:
            data = agent_service.chat(
                db,
                principal,
                message=payload.message,
                session_id=payload.session_id,
                confirm_token=payload.confirm_token,
                cancel=payload.cancel,
                on_progress=on_progress,
            )
            for event in _events(data):
                channel.put(event)
        except AppError as exc:
            channel.put({"type": "error", "code": exc.code, "message": exc.message})
        except Exception:  # noqa: BLE001
            logger.exception("agent chat failed")
            channel.put({"type": "error", "code": 4000, "message": "Agent 处理失败，请稍后重试"})
        finally:
            finished.set()

    threading.Thread(target=worker, daemon=True).start()

    while True:
        try:
            event = channel.get(timeout=0.1)
        except queue.Empty:
            if finished.is_set():
                break
            continue
        yield _format_event(event)

    while not channel.empty():
        yield _format_event(channel.get_nowait())


@router.get("/sessions")
def list_sessions(
    request: Request,
    limit: int = 20,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_principal),
):
    return ok(request, agent_history_service.list_sessions(db, principal, limit))


@router.get("/metrics")
def metrics(
    request: Request,
    days: int = 7,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_principal),
):
    return ok(request, agent_metrics_service.summary(db, principal, days))


@router.get("/route-keywords")
def list_route_keywords(
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_principal),
):
    return ok(request, agent_route_service.list_keywords(db, principal))


@router.put("/route-keywords")
def update_route_keywords(
    payload: RouteKeywordsIn,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_principal),
):
    return ok(
        request,
        agent_route_service.replace_domain_keywords(
            db, principal, payload.domain, payload.keywords
        ),
    )


@router.get("/sessions/{session_id}/messages")
def session_messages(
    session_id: str,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_principal),
):
    return ok(
        request,
        {
            "session_id": session_id,
            "messages": agent_history_service.session_messages(db, principal, session_id),
        },
    )


@router.post("/chat")
def chat(
    payload: ChatIn,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_principal),
):
    return StreamingResponse(
        _progress_stream(payload, db, principal),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/feedback")
def submit_feedback(
    payload: FeedbackIn,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_principal),
):
    if not (payload.question or payload.answer):
        raise AppError(2001, "反馈内容为空", 400)
    data = agent_history_service.record_feedback(
        db,
        principal,
        session_id=payload.session_id,
        rating=payload.rating,
        question=payload.question,
        answer=payload.answer,
        reason=payload.reason,
        comment=payload.comment,
    )
    return ok(request, data)
