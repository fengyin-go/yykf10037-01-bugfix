"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class TransportService(BaseModuleService):
    MODULE = "transport"
    ENTITY = "交通单"
    OPERATION_TERM = "确认发车"
    LIST_FIELDS = ["车辆编号", "车辆类型", "出发地点", "目的地", "运输任务", "驾驶员", "调度状态", "备注说明"]
    REQUIRED_FIELDS = ["车辆编号", "车辆类型", "出发地点"]
    STATUS_ORDER = ["草稿", "待确认", "运输中", "已完成"]
    ACTION_RULES = {"确认发车": "运输中", "改派任务": "待确认", "完成运输": "已完成"}
    NEGATIVE_ACTIONS = []
