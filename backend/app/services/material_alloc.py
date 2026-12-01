"""物资调配领域服务：审批调配必须使用与队伍调度同一张已受理回执。

现场手工单不参与回执配对，继续按原流程单独办理。
"""
from __future__ import annotations

from typing import Any

from app.services import dispatch
from app.services.base import BaseModuleService


class MaterialAllocService(BaseModuleService):
    MODULE = "material_alloc"
    ENTITY = "调配单"
    OPERATION_TERM = "审批调配"
    LIST_FIELDS = ["物资名称", "调配数量", "来源站点", "目标地点", "调配时间", "接收单位", "调配状态", "备注说明"]
    REQUIRED_FIELDS = ["物资名称", "调配数量", "来源站点"]
    STATUS_ORDER = ["草稿", "待审批", "运输中", "已签收"]
    ACTION_RULES = {"审批调配": "运输中", "追加调拨": "待审批", "确认签收": "已签收"}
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

        if action == "审批调配":
            allowed, reason = dispatch.material_approval_status(
                entry, receipt=receipt, receipt_id=receipt_id)
            if not allowed:
                return None, reason, dispatch.receipt_view_for_order(entry)
        elif action == "确认签收":
            if entry.get("withdrawn") or entry.get("status") == dispatch.ORDER_WITHDRAWN:
                return None, "该调配单已撤回，不能确认签收", dispatch.receipt_view_for_order(entry)
            if entry.get("status") != "运输中":
                return None, "只有运输中的调配单才能确认签收", dispatch.receipt_view_for_order(entry)
        elif action == "追加调拨":
            if entry.get("withdrawn") or entry.get("status") == dispatch.ORDER_WITHDRAWN:
                return None, "该调配单已撤回，不能追加调拨", dispatch.receipt_view_for_order(entry)

        updated, message, _ = super().run_action(entry_id, action, **options)
        if updated is None:
            return updated, message, dispatch.receipt_view_for_order(entry)
        return updated, message, dispatch.receipt_view_for_order(updated)
