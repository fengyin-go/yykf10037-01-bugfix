"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class RestoreService(BaseModuleService):
    MODULE = "restore"
    ENTITY = "重建方案"
    OPERATION_TERM = "审批动工"
    LIST_FIELDS = ["方案编号", "重建区域", "重建内容", "预计周期", "责任人", "实施情况", "方案状态", "备注说明"]
    REQUIRED_FIELDS = ["方案编号", "重建区域", "重建内容"]
    STATUS_ORDER = ["草稿", "待审批", "施工中", "已竣工"]
    ACTION_RULES = {"审批动工": "施工中", "追加资金": "待审批", "竣工验收": "已竣工"}
    NEGATIVE_ACTIONS = []
