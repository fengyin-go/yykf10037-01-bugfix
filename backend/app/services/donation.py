"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class DonationService(BaseModuleService):
    MODULE = "donation"
    ENTITY = "捐赠记录"
    OPERATION_TERM = "审批分配"
    LIST_FIELDS = ["捐赠方", "捐赠内容", "评估价值", "接收日期", "分配方案", "接收单位", "捐赠状态", "备注说明"]
    REQUIRED_FIELDS = ["捐赠方", "捐赠内容", "评估价值"]
    STATUS_ORDER = ["草稿", "待审批", "已分配", "已结清"]
    ACTION_RULES = {"审批分配": "已分配", "调整分配": "草稿", "结清登记": "已结清"}
    NEGATIVE_ACTIONS = []
