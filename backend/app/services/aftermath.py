"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class AftermathService(BaseModuleService):
    MODULE = "aftermath"
    ENTITY = "善后记录"
    OPERATION_TERM = "跟踪进展"
    LIST_FIELDS = ["涉及家庭", "善后事项", "处理进展", "责任单位", "开始日期", "预计完成", "善后状态", "备注说明"]
    REQUIRED_FIELDS = ["涉及家庭", "善后事项", "处理进展"]
    STATUS_ORDER = ["草稿", "跟踪中", "待结案", "已结案"]
    ACTION_RULES = {"跟踪进展": "跟踪中", "追加措施": "草稿", "确认结案": "已结案"}
    NEGATIVE_ACTIONS = []
