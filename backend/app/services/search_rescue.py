"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class SearchRescueService(BaseModuleService):
    MODULE = "search_rescue"
    ENTITY = "搜救记录"
    OPERATION_TERM = "确认进度"
    LIST_FIELDS = ["搜救区域", "搜救对象", "搜救状态", "搜救人员", "开始时间", "发现情况", "记录时间", "备注说明"]
    REQUIRED_FIELDS = ["搜救区域", "搜救对象", "搜救状态"]
    STATUS_ORDER = ["草稿", "搜救中", "待确认", "已完成"]
    ACTION_RULES = {"确认进度": "待确认", "增加力量": "搜救中", "完成搜救": "已完成"}
    NEGATIVE_ACTIONS = []
