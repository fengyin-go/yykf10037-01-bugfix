"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class FirstAidService(BaseModuleService):
    MODULE = "first_aid"
    ENTITY = "救治记录"
    OPERATION_TERM = "确认转送"
    LIST_FIELDS = ["伤者姓名", "伤情类别", "救治措施", "救治人员", "救治时间", "转运去向", "救治状态", "备注说明"]
    REQUIRED_FIELDS = ["伤者姓名", "伤情类别", "救治措施"]
    STATUS_ORDER = ["草稿", "待确认", "已转送", "已出院"]
    ACTION_RULES = {"确认转送": "已转送", "就地处置": "待确认", "出院登记": "已出院"}
    NEGATIVE_ACTIONS = []
