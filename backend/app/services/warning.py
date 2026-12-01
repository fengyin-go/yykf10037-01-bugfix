"""预警发布领域服务：字段、状态和动作来自业务配置，含跨模块联动。

数据流：预警已发布 → 影响避难场所启用状态
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.services.orchestrator import on_warning_published


class WarningService(BaseModuleService):
    MODULE = "warning"
    ENTITY = "预警"
    OPERATION_TERM = "确认接收"
    LIST_FIELDS = ["预警编号", "预警类型", "发布范围", "发布时间", "接收确认", "解除条件", "预警状态", "备注说明"]
    REQUIRED_FIELDS = ["预警编号", "预警类型", "发布范围"]
    STATUS_ORDER = ["草稿", "待确认", "已发布", "已解除"]
    ACTION_RULES = {"确认接收": "已发布", "扩大范围": "待确认", "解除预警": "已解除"}
    NEGATIVE_ACTIONS = []

    def run_action(
        self, entry_id: int, action: str, **options: Any
    ) -> tuple[dict[str, Any] | None, str, dict[str, Any] | None]:
        entry, message, _ = super().run_action(entry_id, action, **options)
        if entry is None:
            return entry, message, None

        # 跨模块联动：预警发布后影响避难场所状态
        if action == "确认接收" and entry.get("status") == "已发布":
            result = on_warning_published(entry_id)
            affected = result.get("affected_shelters", 0)
            if affected > 0:
                message += f"；该预警已影响{affected}个避难场所（推进为待准备状态）"
        return entry, message, None