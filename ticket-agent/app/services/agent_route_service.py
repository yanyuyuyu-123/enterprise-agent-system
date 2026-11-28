"""Supervisor 路由词表维护：把关键词从代码搬到数据库，支持在线增删。"""

from __future__ import annotations

from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.agents import supervisor
from app.core.errors import AppError
from app.models.misc import AgentRouteKeyword
from app.services.permission_service import Principal, require_permission

DOMAINS = (
    "business",
    "finance",
    "operations",
    "knowledge",
    "work_order",
    "calculator",
    "vehicle",
)
KEYWORD_MAX_LEN = 64


def seed_defaults(db: Session) -> int:
    """表为空时把代码内置词表灌入，保证首次上线后路由行为与原来一致。"""
    existing = db.scalar(select(func.count()).select_from(AgentRouteKeyword)) or 0
    if existing:
        return 0
    rows = [
        AgentRouteKeyword(domain=domain, keyword=word)
        for domain, words in supervisor.DOMAIN_KEYWORDS.items()
        for word in words
    ]
    db.add_all(rows)
    db.commit()
    supervisor.invalidate_keyword_cache()
    return len(rows)


def list_keywords(db: Session, principal: Principal) -> dict[str, Any]:
    require_permission(principal, "config", "config")
    seed_defaults(db)
    rows = db.scalars(
        select(AgentRouteKeyword).order_by(AgentRouteKeyword.domain, AgentRouteKeyword.id)
    ).all()
    grouped: dict[str, list[str]] = {domain: [] for domain in DOMAINS}
    for row in rows:
        grouped.setdefault(row.domain, []).append(row.keyword)
    return {
        "domains": [{"domain": domain, "keywords": grouped.get(domain, [])} for domain in DOMAINS],
        "defaults": {
            domain: list(words) for domain, words in supervisor.DOMAIN_KEYWORDS.items()
        },
    }


def replace_domain_keywords(
    db: Session, principal: Principal, domain: str, keywords: list[str]
) -> dict[str, Any]:
    require_permission(principal, "config", "config")
    if domain not in DOMAINS:
        raise AppError(1000, "领域不合法", 400)

    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in keywords:
        word = str(raw).strip()
        if not word:
            continue
        if len(word) > KEYWORD_MAX_LEN:
            raise AppError(1000, f"关键词不能超过 {KEYWORD_MAX_LEN} 个字符", 400)
        if word in seen:
            continue
        seen.add(word)
        cleaned.append(word)

    db.execute(delete(AgentRouteKeyword).where(AgentRouteKeyword.domain == domain))
    db.add_all(AgentRouteKeyword(domain=domain, keyword=word) for word in cleaned)
    db.commit()
    supervisor.invalidate_keyword_cache()
    return {"domain": domain, "keywords": cleaned}
