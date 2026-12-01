"""灾害事件领域服务：字段、状态和动作来自业务配置，含跨模块联动。

确认响应改为"一事件一确认回执"：
- 第一次确认生成回执和一对自动派单；
- 断网/重复点击/接班重提都复用同一张回执，不重复建单；
- 解除灾害时撤回尚未执行的自动派单。
"""
from __future__ import annotations

from typing import Any

from app.services import dispatch
from app.services.base import BaseModuleService


class DisasterEventService(BaseModuleService):
    MODULE = "disaster_event"
    ENTITY = "灾害"
    OPERATION_TERM = "确认响应"
    LIST_FIELDS = ["灾害名称", "灾害类型", "发生地点", "发生时间", "影响范围", "预警等级", "事件状态", "备注说明"]
    REQUIRED_FIELDS = ["灾害名称", "灾害类型", "发生地点"]
    STATUS_ORDER = ["草稿", "待响应", "处置中", "已解除"]
    ACTION_RULES = {"确认响应": "处置中", "升级等级": "待响应", "解除灾害": "已解除"}
    NEGATIVE_ACTIONS = []

    def run_action(
        self,
        entry_id: int,
        action: str,
        *,
        receipt_id: int | None = None,
        interrupt_after: str | None = None,
    ) -> tuple[dict[str, Any] | None, str, dict[str, Any] | None]:
        entry = self.get_entry(entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在或已归档", None

        if action not in self.ACTION_RULES:
            return None, f"动作「{action}」不属于{self.MODULE}可执行范围", None

        if action == "确认响应":
            return self._confirm(entry, receipt_id=receipt_id, interrupt_after=interrupt_after)
        if action == "解除灾害":
            return self._release(entry)
        return self._apply(entry, action)

    def _confirm(
        self,
        entry: dict[str, Any],
        *,
        receipt_id: int | None,
        interrupt_after: str | None,
    ) -> tuple[dict[str, Any] | None, str, dict[str, Any] | None]:
        if entry.get("status") == "已解除":
            return None, "灾害事件已解除，不能确认响应", dispatch.public_receipt(
                dispatch.receipt_for_event(entry["id"]))

        result = dispatch.confirm_response(
            entry["id"], receipt_id=receipt_id, interrupt_after=interrupt_after)
        if not result.get("ok"):
            return None, result.get("message", "确认响应失败"), result.get("receipt")

        # 只有回执真正受理后才推进事件状态；办理中保持原状态，保证可续办。
        if result.get("status") == dispatch.RECEIPT_ACCEPTED:
            entry["status"] = "处置中"
            entry["事件状态"] = "处置中"
            entry["pending"] = True
            entry["receipt_id"] = result["receipt_id"]
            entry["确认回执"] = result["receipt_id"]
        entry["receipt_status"] = result.get("status")
        return entry, result.get("message", ""), result.get("receipt")

    def _release(self, entry: dict[str, Any]) -> tuple[dict[str, Any] | None, str, dict[str, Any] | None]:
        entry["status"] = "已解除"
        entry["事件状态"] = "已解除"
        entry["pending"] = False
        result = dispatch.close_disaster(entry["id"])
        withdrawn = result.get("withdrawn", [])
        kept = result.get("kept", [])
        message = "灾害已解除"
        if withdrawn:
            message += f"；撤回未执行配套单{len(withdrawn)}张"
        if kept:
            message += f"；已执行单据{len(kept)}张仍可按原单归建/签收"
        receipt = dispatch.receipt_for_event(entry["id"])
        return entry, message, dispatch.public_receipt(receipt)

    def _apply(self, entry: dict[str, Any], action: str) -> tuple[dict[str, Any] | None, str, dict[str, Any] | None]:
        target = self.ACTION_RULES[action]
        entry["status"] = target
        entry["事件状态"] = target
        entry["pending"] = target != self.STATUS_ORDER[-1]
        return entry, f"{self.ENTITY}已{action}", None
