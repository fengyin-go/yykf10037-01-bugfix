"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class VolunteerService(BaseModuleService):
    MODULE = "volunteer"
    ENTITY = "志愿者"
    OPERATION_TERM = "确认到岗"
    LIST_FIELDS = ["姓名", "特长", "调配岗位", "到岗时间", "工作时长", "指派人员", "志愿状态", "备注说明"]
    REQUIRED_FIELDS = ["姓名", "特长", "调配岗位"]
    STATUS_ORDER = ["草稿", "待到岗", "在岗中", "已撤离"]
    ACTION_RULES = {"确认到岗": "在岗中", "调整岗位": "待到岗", "组织撤离": "已撤离"}
    NEGATIVE_ACTIONS = []
