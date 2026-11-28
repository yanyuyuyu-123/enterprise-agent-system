"""Agent 运行看板：从 agent_logs 汇总工具成功率、耗时、降级与各域请求量。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import sqlalchemy as sa
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.misc import AgentFeedback, AgentLog
from app.services.permission_service import Principal, require_permission

ROUTE_MISS_INTENT = "route_miss"


def _rate(success: int, total: int) -> float:
    return round(success / total, 4) if total else 1.0


def summary(db: Session, principal: Principal, days: int = 7) -> dict[str, Any]:
    require_permission(principal, "report", "read")
    days = max(1, min(days, 90))
    since = datetime.now(UTC) - timedelta(days=days)
    in_range = AgentLog.created_at >= since
    failed_expr = sa.case((AgentLog.success.is_(False), 1), else_=0)

    total = db.scalar(select(func.count()).select_from(AgentLog).where(in_range)) or 0
    failed = db.scalar(select(func.sum(failed_expr)).where(in_range)) or 0
    avg_latency = db.scalar(select(func.avg(AgentLog.latency_ms)).where(in_range)) or 0
    degraded = (
        db.scalar(
            select(func.count())
            .select_from(AgentLog)
            .where(in_range, AgentLog.error_code.is_not(None))
        )
        or 0
    )

    by_agent_rows = db.execute(
        select(
            AgentLog.agent_name,
            func.count().label("total"),
            func.sum(failed_expr).label("failed"),
            func.avg(AgentLog.latency_ms).label("avg_latency"),
        )
        .where(in_range)
        .group_by(AgentLog.agent_name)
        .order_by(func.count().desc())
    ).all()
    by_agent = [
        {
            "agent_name": name,
            "total": int(row_total),
            "failed": int(row_failed or 0),
            "success_rate": _rate(int(row_total) - int(row_failed or 0), int(row_total)),
            "avg_latency_ms": round(float(row_latency or 0), 1),
        }
        for name, row_total, row_failed, row_latency in by_agent_rows
    ]

    by_tool_rows = db.execute(
        select(
            AgentLog.tool_name,
            func.count().label("total"),
            func.sum(failed_expr).label("failed"),
        )
        .where(in_range)
        .group_by(AgentLog.tool_name)
        .order_by(func.sum(failed_expr).desc(), func.count().desc())
        .limit(10)
    ).all()
    by_tool = [
        {"tool_name": name, "total": int(row_total), "failed": int(row_failed or 0)}
        for name, row_total, row_failed in by_tool_rows
    ]

    feedback_total = (
        db.scalar(
            select(func.count()).select_from(AgentFeedback).where(AgentFeedback.created_at >= since)
        )
        or 0
    )
    feedback_negative = (
        db.scalar(
            select(func.count())
            .select_from(AgentFeedback)
            .where(AgentFeedback.created_at >= since, AgentFeedback.rating < 0)
        )
        or 0
    )

    miss_rows = db.execute(
        select(AgentLog.input_summary, func.count().label("count"))
        .where(in_range, AgentLog.intent == ROUTE_MISS_INTENT)
        .group_by(AgentLog.input_summary)
        .order_by(func.count().desc())
        .limit(20)
    ).all()

    return {
        "days": days,
        "since": since.isoformat(),
        "total": total,
        "failed": int(failed),
        "success_rate": _rate(total - int(failed), total),
        "avg_latency_ms": round(float(avg_latency), 1),
        "degraded": degraded,
        "by_agent": by_agent,
        "by_tool": by_tool,
        "feedback": {"total": feedback_total, "negative": feedback_negative},
        "route_misses": [
            {"question": question or "", "count": int(count)} for question, count in miss_rows
        ],
    }


def record_route_miss(db: Session, principal: Principal, session_id: str, question: str) -> None:
    """记录没有命中任何领域关键词、最后兜底到工单域的问题，供词表按频次扩充。"""
    db.add(
        AgentLog(
            session_id=session_id[:64],
            user_id=principal.user_id,
            agent_name="supervisor",
            intent=ROUTE_MISS_INTENT,
            tool_name="route_domain",
            input_summary=question.strip()[:500],
            output_summary="未命中领域关键词，兜底到工单域",
            success=True,
            error_code=None,
            latency_ms=0,
        )
    )
    try:
        db.commit()
    except Exception:  # noqa: BLE001
        db.rollback()
