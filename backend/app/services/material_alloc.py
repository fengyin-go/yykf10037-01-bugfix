"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class MaterialAllocService(BaseModuleService):
    MODULE = "material_alloc"
    ENTITY = "调配单"
    OPERATION_TERM = "审批调配"
    LIST_FIELDS = ["物资名称", "调配数量", "来源站点", "目标地点", "调配时间", "接收单位", "调配状态", "备注说明"]
    REQUIRED_FIELDS = ["物资名称", "调配数量", "来源站点"]
    STATUS_ORDER = ["草稿", "待审批", "运输中", "已签收"]
    ACTION_RULES = {"审批调配": "运输中", "追加调拨": "待审批", "确认签收": "已签收"}
    NEGATIVE_ACTIONS = []
