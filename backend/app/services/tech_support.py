"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class TechSupportService(BaseModuleService):
    MODULE = "tech_support"
    ENTITY = "支撑记录"
    OPERATION_TERM = "确认投入"
    LIST_FIELDS = ["技术类型", "支撑事项", "投入设备", "操作人员", "支撑时段", "产出结果", "支撑状态", "备注说明"]
    REQUIRED_FIELDS = ["技术类型", "支撑事项", "投入设备"]
    STATUS_ORDER = ["草稿", "待确认", "运行中", "已撤出"]
    ACTION_RULES = {"确认投入": "运行中", "追加设备": "草稿", "执行撤出": "已撤出"}
    NEGATIVE_ACTIONS = []
