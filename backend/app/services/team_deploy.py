"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class TeamDeployService(BaseModuleService):
    MODULE = "team_deploy"
    ENTITY = "调度单"
    OPERATION_TERM = "确认出动"
    LIST_FIELDS = ["队伍名称", "出动人数", "装备清单", "出动时间", "目标区域", "负责人", "调度状态", "备注说明"]
    REQUIRED_FIELDS = ["队伍名称", "出动人数", "装备清单"]
    STATUS_ORDER = ["草稿", "待确认", "已出动", "已归建"]
    ACTION_RULES = {"确认出动": "已出动", "调整部署": "草稿", "执行归建": "已归建"}
    NEGATIVE_ACTIONS = []
