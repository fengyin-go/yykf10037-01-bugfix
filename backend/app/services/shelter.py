"""__NAME__领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ShelterService(BaseModuleService):
    MODULE = "shelter"
    ENTITY = "场所"
    OPERATION_TERM = "确认准备"
    LIST_FIELDS = ["场所名称", "场所类型", "容纳人数", "所在区域", "设施情况", "管理单位", "场所状态", "备注说明"]
    REQUIRED_FIELDS = ["场所名称", "场所类型", "容纳人数"]
    STATUS_ORDER = ["草稿", "待准备", "已启用", "已关闭"]
    ACTION_RULES = {"确认准备": "已启用", "扩容调整": "待准备", "关闭撤离": "已关闭"}
    NEGATIVE_ACTIONS = []
