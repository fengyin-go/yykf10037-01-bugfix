"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class AffiliateService(BaseModuleService):
    MODULE = "affiliate"
    ENTITY = "安置记录"
    OPERATION_TERM = "确认供给"
    LIST_FIELDS = ["安置点名称", "容纳人数", "已安置人数", "物资供给", "管理人员", "启用日期", "安置状态", "备注说明"]
    REQUIRED_FIELDS = ["安置点名称", "容纳人数", "已安置人数"]
    STATUS_ORDER = ["草稿", "待确认", "已启用", "已撤离"]
    ACTION_RULES = {"确认供给": "已启用", "追加物资": "草稿", "组织撤离": "已撤离"}
    NEGATIVE_ACTIONS = []
