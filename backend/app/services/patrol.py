"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class PatrolService(BaseModuleService):
    MODULE = "patrol"
    ENTITY = "巡逻记录"
    OPERATION_TERM = "签认处置"
    LIST_FIELDS = ["巡逻区域", "巡逻人员", "巡逻时间", "发现隐患", "处置措施", "复查状态", "巡逻结论", "备注说明"]
    REQUIRED_FIELDS = ["巡逻区域", "巡逻人员", "巡逻时间"]
    STATUS_ORDER = ["草稿", "待签认", "已处置", "已复查"]
    ACTION_RULES = {"签认处置": "已处置", "追加整改": "待签认", "复查通过": "已复查"}
    NEGATIVE_ACTIONS = []
