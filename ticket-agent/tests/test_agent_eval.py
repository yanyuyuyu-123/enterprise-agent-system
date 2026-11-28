"""问答评测集：验证“答得对不对”的基线，而不只是接口通不通。

用法：改完路由词表、提示词或业务逻辑后执行
``pytest tests/test_agent_eval.py -q``，确认没有把原本答对的问题改坏。
"""

from __future__ import annotations

import pytest

from app.agents import supervisor
from app.tools.registry import TOOLS, WRITE_TOOLS
from tests.eval_cases import ROUTE_CASES, RULE_ONLY_CASES

EXPECTED_TOOL_COUNT = 46


@pytest.mark.parametrize(
    ("question", "expected_domain", "note"),
    ROUTE_CASES,
    ids=[f"{domain}-{index}" for index, (_, domain, _) in enumerate(ROUTE_CASES)],
)
def test_route_expectation(question: str, expected_domain: str, note: str) -> None:
    assert supervisor.route_domain(question) == expected_domain, f"{question} · {note}"


KEYWORD_CASES = [case for case in ROUTE_CASES if case[0] not in RULE_ONLY_CASES]
KEYWORD_CASE_IDS = [
    f"kw-{index}" for index, (question, _, _) in enumerate(KEYWORD_CASES)
]


@pytest.mark.parametrize(
    ("question", "expected_domain", "note"), KEYWORD_CASES, ids=KEYWORD_CASE_IDS
)
def test_question_hits_domain_keyword(question: str, expected_domain: str, note: str) -> None:
    """除明确的兜底用例外，评测问题都应被关键词命中，避免悄悄退化成兜底。"""
    assert supervisor.has_domain_keyword(question), question


def test_route_cases_cover_every_domain() -> None:
    covered = {domain for _, domain, _ in ROUTE_CASES}
    assert covered == set(supervisor.DOMAIN_KEYWORDS)


def test_tool_registry_baseline() -> None:
    """工具注册表规模与结构基线：数量、权限、schema、处理器缺一不可。"""
    assert len(TOOLS) == EXPECTED_TOOL_COUNT
    assert len(WRITE_TOOLS) > 0

    for name, spec in TOOLS.items():
        assert spec.name == name, name
        assert spec.description, name
        assert spec.input_schema.get("type") == "object", name
        assert spec.output_schema.get("type") == "object", name
        assert len(spec.required_permission) == 2, name
        assert all(spec.required_permission), name
        assert callable(spec.handler), name
        assert spec.timeout_s > 0, name
        assert spec.max_retries >= 0, name

    for name in WRITE_TOOLS:
        assert TOOLS[name].is_write is True, name
    assert WRITE_TOOLS == frozenset(name for name, spec in TOOLS.items() if spec.is_write)
