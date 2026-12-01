"""队伍调度领域服务：确认出动必须以已受理的确认回执为准，并要求配套物资单就绪。

现场手工单（source=manual）不参与回执配对，继续按原流程单独办理。
"""
from __future__ import annotations

from typing import Any

from app.services import dispatch
from app.services.base import BaseModuleService


class TeamDeployService(BaseModuleService):
    MODULE = "team_deploy"
    ENTITY = "调度单"
    OPERATION_TERM = "确认出动"
    LIST_FIELDS = ["队伍名称", "出动人数", "装备清单", "出动时间", "目标区域", "负责人", "调度状态", "备注说明"]
    REQUIRED_FIELDS = ["队伍名称", "出动人数", "装备清单"]
    STATUS_ORDER = ["草稿", "待确认", "已出动", "已归建"]
    ACTION_RULES = {"确认出动": "已出动", "调整部署": "草稿", "执行归建": "已归建"}
    NEGATIVE_ACTIONS = []

    def run_action(
        self,
        entry_id: int,
        action: str,
        *,
        receipt_id: int | None = None,
        **options: Any,
    ) -> tuple[dict[str, Any] | None, str, dict[str, Any] | None]:
        entry = self.get_entry(entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在或已归档", None

        receipt = dispatch.find_receipt(receipt_id) if receipt_id is not None else None
        if receipt_id is not None and receipt is None:
            return None, f"确认回执 {receipt_id} 不存在", None

        if action == "确认出动":
            allowed, reason = dispatch.team_departure_status(
                entry, receipt=receipt, receipt_id=receipt_id)
            if not allowed:
                return None, reason, dispatch.receipt_view_for_order(entry)
        elif action == "执行归建":
            if entry.get("withdrawn") or entry.get("status") == dispatch.ORDER_WITHDRAWN:
                return None, "该调度单已撤回，不能执行归建", dispatch.receipt_view_for_order(entry)
            if entry.get("status") != "已出动":
                return None, "只有已出动的调度单才能执行归建", dispatch.receipt_view_for_order(entry)
        elif action == "调整部署":
            if entry.get("withdrawn") or entry.get("status") == dispatch.ORDER_WITHDRAWN:
                return None, "该调度单已撤回，不能调整部署", dispatch.receipt_view_for_order(entry)

        result = super().run_action(entry_id, action, **options)
        updated, message, _ = result
        if updated is None:
            return updated, message, dispatch.receipt_view_for_order(entry)
        if action == "确认出动":
            updated["出动状态时间"] = dispatch.literal_now()
        return updated, message, dispatch.receipt_view_for_order(updated)
