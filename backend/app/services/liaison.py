"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class LiaisonService(BaseModuleService):
    MODULE = "liaison"
    ENTITY = "联络记录"
    OPERATION_TERM = "跟踪回复"
    LIST_FIELDS = ["联络对象", "联络事项", "联络方式", "联络时间", "回复情况", "联络人员", "联络状态", "备注说明"]
    REQUIRED_FIELDS = ["联络对象", "联络事项", "联络方式"]
    STATUS_ORDER = ["草稿", "联络中", "待回复", "已闭环"]
    ACTION_RULES = {"跟踪回复": "联络中", "升级联络": "草稿", "闭环归档": "已闭环"}
    NEGATIVE_ACTIONS = []
