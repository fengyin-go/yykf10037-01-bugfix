"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class CommTowerService(BaseModuleService):
    MODULE = "comm_tower"
    ENTITY = "通信站"
    OPERATION_TERM = "确认架设"
    LIST_FIELDS = ["站点位置", "覆盖范围", "设备类型", "信号强度", "架设时间", "维护人员", "站点状态", "备注说明"]
    REQUIRED_FIELDS = ["站点位置", "覆盖范围", "设备类型"]
    STATUS_ORDER = ["草稿", "待架设", "运行中", "已拆除"]
    ACTION_RULES = {"确认架设": "运行中", "调整位置": "待架设", "执行拆除": "已拆除"}
    NEGATIVE_ACTIONS = []
