"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class SupplyStationService(BaseModuleService):
    MODULE = "supply_station"
    ENTITY = "储备站"
    OPERATION_TERM = "审批启用"
    LIST_FIELDS = ["站点名称", "站点位置", "物资品类", "现存数量", "管理人员", "启用日期", "站点状态", "备注说明"]
    REQUIRED_FIELDS = ["站点名称", "站点位置", "物资品类"]
    STATUS_ORDER = ["草稿", "待审批", "已启用", "已封存"]
    ACTION_RULES = {"审批启用": "已启用", "物资盘点": "草稿", "关闭封存": "已封存"}
    NEGATIVE_ACTIONS = []
