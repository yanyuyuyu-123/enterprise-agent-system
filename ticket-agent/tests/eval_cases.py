"""Agent 问答评测集：固定一批真实问法，标好期望领域。

改动路由词表、提示词或业务逻辑后，先跑 ``pytest tests/test_agent_eval.py``，
确认没有把原本答对的问题改坏。
"""

from __future__ import annotations

# (问题, 期望领域, 备注)
ROUTE_CASES: list[tuple[str, str, str]] = [
    # 工单域
    ("帮我建一个设备维修工单", "work_order", "建单意图"),
    ("WO20250101001 现在什么状态", "work_order", "工单号优先归工单域"),
    ("我负责的待处理工单有哪些", "work_order", "常见工单查询"),
    # 知识库域
    ("差旅报销制度有什么规定", "knowledge", "制度条款查询"),
    ("合同审批流程是什么", "knowledge", "流程查询"),
    ("安全生产手册在哪能查", "knowledge", "手册查询"),
    # 运营分析域
    ("本月库存和销售情况", "operations", "库存销售汇总"),
    ("采购和入库的台账给我看看", "operations", "台账查询"),
    ("哪些客户这个月下单最多", "operations", "客户订单统计"),
    # 财务域
    ("本月收入、成本和利润", "finance", "财务三口径"),
    ("现在应收应付账龄怎么样", "finance", "账龄查询"),
    ("公司资金余额还有多少", "finance", "资金余额"),
    # 业务单据域
    ("帮我创建一个销售单草稿", "business", "建单动作优先归业务域"),
    ("查一下采购单 PO20250101001", "business", "按单号查单据"),
    ("有哪些采购单还没审核", "business", "待办单据查询"),
    # 车辆域
    ("半挂车现在有几台能派", "vehicle", "可派车辆查询"),
    ("帮我提交一个派车申请", "vehicle", "派车写操作入口"),
    ("这个月车辆里程和油耗多少", "vehicle", "运输统计"),
    # 计算器域
    ("1+2 等于多少", "calculator", "口算"),
    ("计算 12 乘以 3", "calculator", "明确计算词"),
    # 无关键词兜底
    ("今天天气怎么样", "work_order", "无领域关键词兜底到工单域"),
]

# 这些用例不依赖关键词命中：一条靠工单号正则，一条本来就是无词兜底
RULE_ONLY_CASES = {"WO20250101001 现在什么状态", "今天天气怎么样"}


def route_case_ids() -> list[str]:
    return [f"{domain}-{index}" for index, (_, domain, _) in enumerate(ROUTE_CASES)]
