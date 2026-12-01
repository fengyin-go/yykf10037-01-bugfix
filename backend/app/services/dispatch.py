"""确认回执与自动派单：一次灾害响应只产生一张队伍调度单 + 一张物资调配单。

设计要点：
- 回执（dispatch receipt）是这次"确认响应"的唯一凭据，按灾害事件收敛。
- 回执状态只有两种：办理中（订单未成对或回执未送达）、已受理（两张单都已就绪）。
- 重试是幂等的：无论点多少次确认、换谁接班，都只会补齐缺失的一侧，不会重复建单。
- 队伍确认出动、物资审批调配都必须凭同一张已受理回执，并且要求另一侧配套单就绪。
- 解除灾害只撤回尚未出动/发货的自动派单；已执行的一侧仍可按原单归建或签收。
- 现场手工单（source=manual）不参与回执配对，继续按原流程单独办理。
"""
from __future__ import annotations

import threading
from datetime import datetime, timezone
from typing import Any

from app.store import store

RECEIPT_IN_PROGRESS = "办理中"
RECEIPT_ACCEPTED = "已受理"
ORDER_WITHDRAWN = "已撤回"

TEAM_MODULE = "team_deploy"
MATERIAL_MODULE = "material_alloc"
PAIRED_MODULES = (TEAM_MODULE, MATERIAL_MODULE)

TEAM_READY = {"待确认"}
MATERIAL_READY = {"待审批"}
# 判定"配套单就绪"时，另一侧已经执行也算就绪，但已撤回/草稿不算。
TEAM_PAIR_READY = {"待确认", "已出动", "已归建"}
MATERIAL_PAIR_READY = {"待审批", "运输中", "已签收"}

_module_lock = threading.RLock()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def literal_now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def _next_id(module: str) -> int:
    rows = store.rows(module)
    return max((int(row.get("id", 0)) for row in rows), default=0) + 1


# ---------------------------------------------------------------------------
# 回执存取
# ---------------------------------------------------------------------------

def find_receipt(receipt_id: int | None) -> dict[str, Any] | None:
    if receipt_id is None:
        return None
    return store.receipts.get(int(receipt_id))


def receipt_for_event(event_id: int) -> dict[str, Any] | None:
    for receipt in store.receipts.values():
        if int(receipt.get("disaster_event_id", 0)) == int(event_id):
            return receipt
    return None


def _receipt_for_order(order: dict[str, Any]) -> dict[str, Any] | None:
    return find_receipt(order.get("dispatch_receipt_id"))


def _order_dict(module: str, order: dict[str, Any] | None) -> dict[str, Any] | None:
    if order is None:
        return None
    return {
        "module": module,
        "id": order.get("id"),
        "status": order.get("status"),
        "receipt_status": order.get("receipt_status"),
        "withdrawn": bool(order.get("withdrawn")),
        "source": order.get("source", "manual"),
        "paired_order_id": order.get("paired_order_id"),
    }


def public_receipt(receipt: dict[str, Any] | None) -> dict[str, Any] | None:
    """把内部回执展开成值班员/两个工作台都能读懂的回执视图。"""
    if receipt is None:
        return None
    team = store.find(TEAM_MODULE, receipt["team_deploy_id"]) if receipt.get("team_deploy_id") else None
    material = (
        store.find(MATERIAL_MODULE, receipt["material_alloc_id"])
        if receipt.get("material_alloc_id")
        else None
    )
    missing = []
    if team is None:
        missing.append(TEAM_MODULE)
    if material is None:
        missing.append(MATERIAL_MODULE)

    accepted = receipt.get("status") == RECEIPT_ACCEPTED
    mismatch_side: str | None = None
    if accepted:
        # 回执已受理时，两侧单据必须都盖同一枚回执章、并且互指对方；
        # 已撤回的单据除外（解除灾害后的合法撤回不算错位）。
        expected_pair = {
            TEAM_MODULE: receipt.get("material_alloc_id"),
            MATERIAL_MODULE: receipt.get("team_deploy_id"),
        }
        for module, order in ((TEAM_MODULE, team), (MATERIAL_MODULE, material)):
            if order is None:
                mismatch_side = module
                break
            if order.get("withdrawn"):
                continue
            if order.get("receipt_status") != RECEIPT_ACCEPTED:
                mismatch_side = module
                break
            if order.get("paired_order_id") not in (None, expected_pair[module]):
                mismatch_side = module
                break
    elif missing:
        mismatch_side = missing[0]

    return {
        "id": receipt["id"],
        "receipt_id": receipt["id"],
        "disaster_event_id": receipt["disaster_event_id"],
        "status": receipt.get("status"),
        "accepted": accepted,
        "closed": bool(receipt.get("closed")),
        "attempts": receipt.get("attempts", 0),
        "created_at": receipt.get("created_at"),
        "updated_at": receipt.get("updated_at"),
        "last_error": receipt.get("last_attempt_error"),
        "team_deploy_id": receipt.get("team_deploy_id"),
        "material_alloc_id": receipt.get("material_alloc_id"),
        "orders": {
            "team_deploy": _order_dict(TEAM_MODULE, team),
            "material_alloc": _order_dict(MATERIAL_MODULE, material),
        },
        "missing_sides": missing,
        "mismatch_side": mismatch_side,
        "withdrawn_sides": list(receipt.get("withdrawn_sides", [])),
        "executed_sides": _executed_sides(team, material),
        "can_team_depart": team_departure_status(team, receipt=receipt)[0],
        "can_material_approve": material_approval_status(material, receipt=receipt)[0],
    }


def _executed_sides(team: dict[str, Any] | None, material: dict[str, Any] | None) -> list[str]:
    sides = []
    if team is not None and team.get("status") == "已出动":
        sides.append(TEAM_MODULE)
    if material is not None and material.get("status") == "运输中":
        sides.append(MATERIAL_MODULE)
    return sides


def _touch(receipt: dict[str, Any]) -> None:
    receipt["updated_at"] = _now()


# ---------------------------------------------------------------------------
# 建单
# ---------------------------------------------------------------------------

def _create_team_order(event: dict[str, Any], receipt: dict[str, Any]) -> dict[str, Any]:
    order = {
        "id": _next_id(TEAM_MODULE),
        "disaster_event_id": event["id"],
        "source": "auto",
        "dispatch_receipt_id": receipt["id"],
        "receipt_status": receipt["status"],
        "paired_module": MATERIAL_MODULE,
        "paired_order_id": None,
        "withdrawn": False,
        "队伍名称": f"应急响应队-{event.get('灾害名称', '')}",
        "出动人数": 30,
        "装备清单": "标准应急救援装备",
        "出动时间": event.get("发生时间", ""),
        "目标区域": event.get("发生地点", ""),
        "负责人": "自动调度",
        "调度状态": "待确认",
        "status": "待确认",
        "pending": True,
        "abnormal": False,
    }
    store.rows(TEAM_MODULE).append(order)
    return order


def _create_material_order(event: dict[str, Any], receipt: dict[str, Any]) -> dict[str, Any]:
    order = {
        "id": _next_id(MATERIAL_MODULE),
        "disaster_event_id": event["id"],
        "source": "auto",
        "dispatch_receipt_id": receipt["id"],
        "receipt_status": receipt["status"],
        "paired_module": TEAM_MODULE,
        "paired_order_id": None,
        "withdrawn": False,
        "物资名称": "应急物资包",
        "调配数量": 500,
        "来源站点": "就近储备站",
        "目标地点": event.get("发生地点", ""),
        "调配时间": event.get("发生时间", ""),
        "接收单位": "应急管理局",
        "调配状态": "待审批",
        "status": "待审批",
        "pending": True,
        "abnormal": False,
    }
    store.rows(MATERIAL_MODULE).append(order)
    return order


def _pair_orders(receipt: dict[str, Any], team: dict[str, Any], material: dict[str, Any]) -> None:
    receipt["team_deploy_id"] = team["id"]
    receipt["material_alloc_id"] = material["id"]
    team["paired_module"] = MATERIAL_MODULE
    team["paired_order_id"] = material["id"]
    material["paired_module"] = TEAM_MODULE
    material["paired_order_id"] = team["id"]


def _stamp_orders(receipt: dict[str, Any], team: dict[str, Any], material: dict[str, Any], status: str) -> None:
    for order in (team, material):
        order["receipt_status"] = status
        if order.get("status") == ORDER_WITHDRAWN:
            order["pending"] = False
            continue
        order["pending"] = order.get("status") in {"待确认", "待审批"}


def _result_for(
    receipt: dict[str, Any],
    *,
    created_dep: int = 0,
    created_alloc: int = 0,
    message: str = "",
    already: bool = False,
) -> dict[str, Any]:
    return {
        "ok": True,
        "receipt_id": receipt["id"],
        "disaster_event_id": receipt["disaster_event_id"],
        "status": receipt["status"],
        "accepted": receipt["status"] == RECEIPT_ACCEPTED,
        "team_deploy_id": receipt.get("team_deploy_id"),
        "material_alloc_id": receipt.get("material_alloc_id"),
        "triggered_deploys": created_dep,
        "triggered_allocs": created_alloc,
        "already_confirmed": already,
        "message": message,
        "receipt": public_receipt(receipt),
    }


# ---------------------------------------------------------------------------
# 确认 / 重试
# ---------------------------------------------------------------------------

def confirm_response(
    event_id: int,
    *,
    receipt_id: int | None = None,
    interrupt_after: str | None = None,
) -> dict[str, Any]:
    """确认灾害响应（幂等）。

    - 第一次确认创建回执和一对自动派单；
    - 重复确认复用同一张回执，只补齐缺失的一侧；
    - ``interrupt_after`` 用于模拟网络中断：
      ``team_deploy``/``team`` 表示刚建完队伍单就断，
      ``ack`` 表示两张单都建好但确认回执没送达。
    """
    with _module_lock:
        event = store.find("disaster_event", int(event_id))
        if event is None:
            return {"ok": False, "error": "灾害事件不存在", "message": "灾害事件不存在"}

        existing = receipt_for_event(event_id)
        if receipt_id is not None:
            if existing is None:
                return {
                    "ok": False,
                    "error": "确认回执不存在",
                    "message": f"确认回执 {receipt_id} 不存在",
                }
            if existing["id"] != int(receipt_id):
                return {
                    "ok": False,
                    "error": "确认回执与原事件不匹配",
                    "message": f"回执 {receipt_id} 不属于灾害事件 {event_id}",
                }

        if event.get("status") == "已解除":
            if existing is not None and existing.get("status") == RECEIPT_ACCEPTED:
                return _result_for(existing, message="灾害已解除，沿用上次已受理的回执")
            return {
                "ok": False,
                "error": "灾害已解除",
                "message": "灾害事件已解除，不能继续确认响应",
                "receipt": public_receipt(existing),
            }

        already = existing is not None and existing.get("status") == RECEIPT_ACCEPTED
        receipt = existing
        if receipt is None:
            receipt = {
                "id": store.next_receipt_id(),
                "disaster_event_id": int(event_id),
                "status": RECEIPT_IN_PROGRESS,
                "team_deploy_id": None,
                "material_alloc_id": None,
                "attempts": 0,
                "created_at": _now(),
                "updated_at": _now(),
                "closed": False,
                "last_attempt_error": None,
                "withdrawn_sides": [],
            }
            store.receipts[receipt["id"]] = receipt
        elif receipt.get("closed"):
            return {
                "ok": False,
                "error": "灾害已解除",
                "message": "该响应已随灾害解除归档，不能重新确认",
                "receipt": public_receipt(receipt),
            }

        receipt["attempts"] = int(receipt.get("attempts", 0)) + 1
        _touch(receipt)

        team = store.find(TEAM_MODULE, receipt["team_deploy_id"]) if receipt.get("team_deploy_id") else None
        material = (
            store.find(MATERIAL_MODULE, receipt["material_alloc_id"])
            if receipt.get("material_alloc_id")
            else None
        )

        created_dep = 0
        created_alloc = 0

        if team is None:
            team = _create_team_order(event, receipt)
            receipt["team_deploy_id"] = team["id"]
            created_dep = 1

        if interrupt_after in ("team", TEAM_MODULE):
            receipt["status"] = RECEIPT_IN_PROGRESS
            receipt["last_attempt_error"] = "确认响应过程中网络中断，队伍调度单已生成，物资调配单待补齐"
            team["receipt_status"] = RECEIPT_IN_PROGRESS
            _touch(receipt)
            return _result_for(
                receipt,
                created_dep=created_dep,
                created_alloc=created_alloc,
                message="确认响应中断：队伍调度单已生成，配套物资调配单尚未生成，请凭原回执重试",
            )

        if material is None:
            material = _create_material_order(event, receipt)
            receipt["material_alloc_id"] = material["id"]
            created_alloc = 1

        _pair_orders(receipt, team, material)

        if interrupt_after in ("ack", "after_orders", "material", MATERIAL_MODULE):
            # 两张单都落地了，但回执在返回途中丢失；状态保持办理中。
            receipt["status"] = RECEIPT_IN_PROGRESS
            receipt["last_attempt_error"] = "确认回执未送达，单据已成对，请重试确认"
            _stamp_orders(receipt, team, material, RECEIPT_IN_PROGRESS)
            _touch(receipt)
            return _result_for(
                receipt,
                created_dep=created_dep,
                created_alloc=created_alloc,
                message="确认响应中断：配套单据已生成但回执未送达，请重试确认",
            )

        receipt["status"] = RECEIPT_ACCEPTED
        receipt["last_attempt_error"] = None
        _stamp_orders(receipt, team, material, RECEIPT_ACCEPTED)
        _touch(receipt)

        if already:
            message = "该灾害响应已确认受理，沿用原回执"
        elif created_dep or created_alloc:
            message = "确认响应已受理：已生成并配对1张队伍调度单和1张物资调配单"
        else:
            message = "确认响应已受理：沿用已有配对单据"
        return _result_for(
            receipt,
            created_dep=created_dep,
            created_alloc=created_alloc,
            message=message,
            already=already,
        )


def retry_receipt(receipt_id: int, *, interrupt_after: str | None = None) -> dict[str, Any]:
    """凭回执重试同一次确认操作。"""
    receipt = find_receipt(receipt_id)
    if receipt is None:
        return {"ok": False, "error": "确认回执不存在", "message": f"确认回执 {receipt_id} 不存在"}
    return confirm_response(
        receipt["disaster_event_id"], receipt_id=receipt["id"], interrupt_after=interrupt_after
    )


# ---------------------------------------------------------------------------
# 执行资格
# ---------------------------------------------------------------------------

def _receipt_matches_order(
    order: dict[str, Any], receipt: dict[str, Any] | None, receipt_id: int | None
) -> tuple[bool, str]:
    if receipt is None:
        return False, "该单据缺少确认回执，不能办理"
    # 单据自身登记的回执必须与交来的回执一致，避免拿别的响应的回执办事。
    if order.get("dispatch_receipt_id") != receipt["id"]:
        return False, (
            f"确认回执 {receipt['id']} 与单据所属回执 "
            f"{order.get('dispatch_receipt_id')} 不匹配"
        )
    if receipt_id is not None and int(receipt_id) != int(receipt["id"]):
        return False, f"确认回执 {receipt_id} 与单据所属回执 {receipt['id']} 不匹配"
    if receipt.get("status") != RECEIPT_ACCEPTED:
        return False, "确认回执尚未受理（仍处于办理中），不能办理"
    if receipt.get("closed"):
        return False, "灾害已解除，该配套单据已停止办理"
    return True, ""


def team_departure_status(
    order: dict[str, Any] | None, *, receipt: dict[str, Any] | None = None, receipt_id: int | None = None
) -> tuple[bool, str]:
    """判断调度单能否确认出动，并给出原因。"""
    if order is None:
        return False, "调度单不存在"
    if order.get("source") != "auto":
        return True, ""  # 现场手工单单独办理，不受回执约束
    if order.get("withdrawn") or order.get("status") == ORDER_WITHDRAWN:
        return False, "该调度单已随灾害解除撤回，不能确认出动"

    # 自动派单一律要求同一张已受理回执，重复点击也必须带对回执。
    receipt = receipt or _receipt_for_order(order)
    ok, message = _receipt_matches_order(order, receipt, receipt_id)
    if not ok:
        return False, message

    if order.get("status") == "已出动":
        return True, "调度单已确认出动，无需重复操作"
    if order.get("status") not in TEAM_READY:
        return False, f"调度单当前状态为{order.get('status')}，不能确认出动"

    material_id = receipt.get("material_alloc_id") or order.get("paired_order_id")
    material = store.find(MATERIAL_MODULE, material_id) if material_id else None
    if material is None:
        return False, "配套物资调配单尚未生成，不能凭单张调度单确认出动"
    if material.get("withdrawn") or material.get("status") == ORDER_WITHDRAWN:
        return False, "配套物资调配单已撤回，不能确认出动"
    if material.get("status") not in MATERIAL_PAIR_READY:
        return False, f"配套物资调配单状态为{material.get('status')}，尚未就绪，不能确认出动"
    return True, ""


def material_approval_status(
    order: dict[str, Any] | None, *, receipt: dict[str, Any] | None = None, receipt_id: int | None = None
) -> tuple[bool, str]:
    """判断调配单能否审批，要求使用同一张已受理回执且调度单就绪。"""
    if order is None:
        return False, "调配单不存在"
    if order.get("source") != "auto":
        return True, ""
    if order.get("withdrawn") or order.get("status") == ORDER_WITHDRAWN:
        return False, "该调配单已随灾害解除撤回，不能审批调配"

    receipt = receipt or _receipt_for_order(order)
    ok, message = _receipt_matches_order(order, receipt, receipt_id)
    if not ok:
        return False, message

    if order.get("status") == "运输中":
        return True, "调配单已审批，无需重复操作"
    if order.get("status") not in MATERIAL_READY:
        return False, f"调配单当前状态为{order.get('status')}，不能审批调配"

    team_id = receipt.get("team_deploy_id") or order.get("paired_order_id")
    team = store.find(TEAM_MODULE, team_id) if team_id else None
    if team is None:
        return False, "配套队伍调度单尚未生成，不能单独审批调配"
    if team.get("withdrawn") or team.get("status") == ORDER_WITHDRAWN:
        return False, "配套队伍调度单已撤回，不能审批调配"
    if team.get("status") not in TEAM_PAIR_READY:
        return False, f"配套队伍调度单状态为{team.get('status')}，尚未就绪，不能审批调配"
    return True, ""


def receipt_view_for_order(order: dict[str, Any] | None) -> dict[str, Any] | None:
    if order is None:
        return None
    return public_receipt(_receipt_for_order(order))


# ---------------------------------------------------------------------------
# 解除灾害
# ---------------------------------------------------------------------------

def close_disaster(event_id: int) -> dict[str, Any]:
    """解除灾害：撤回尚未出动/发货的自动派单，已执行的一侧保留。"""
    with _module_lock:
        withdrawn: list[dict[str, Any]] = []
        kept: list[dict[str, Any]] = []
        receipts = [
            receipt for receipt in store.receipts.values()
            if int(receipt.get("disaster_event_id", 0)) == int(event_id)
        ]
        for receipt in receipts:
            receipt["closed"] = True
            sides: list[str] = []
            for module in PAIRED_MODULES:
                order_id = receipt.get("team_deploy_id") if module == TEAM_MODULE else receipt.get("material_alloc_id")
                order = store.find(module, order_id) if order_id else None
                if order is None:
                    continue
                if order.get("source") != "auto":
                    continue
                if _is_unstarted(module, order):
                    order["previous_status"] = order.get("status")
                    order["status"] = ORDER_WITHDRAWN
                    order["调度状态" if module == TEAM_MODULE else "调配状态"] = ORDER_WITHDRAWN
                    order["withdrawn"] = True
                    order["pending"] = False
                    order["receipt_status"] = ORDER_WITHDRAWN
                    sides.append(module)
                    withdrawn.append({"module": module, "id": order["id"]})
                else:
                    kept.append({"module": module, "id": order["id"], "status": order.get("status")})
            receipt["withdrawn_sides"] = sides
            _touch(receipt)
        return {
            "event_id": event_id,
            "withdrawn": withdrawn,
            "kept": kept,
            "receipts": [public_receipt(receipt) for receipt in receipts],
        }


def _is_unstarted(module: str, order: dict[str, Any]) -> bool:
    status = order.get("status")
    if module == TEAM_MODULE:
        return status in {"草稿", "待确认"}
    return status in {"草稿", "待审批"}


def dispatch_summary(event_id: int) -> dict[str, Any]:
    """按灾害事件汇总回执与自动派单，供事件详情/回执页使用。"""
    receipt = receipt_for_event(event_id)
    orders = {
        module: [
            row for row in store.rows(module)
            if row.get("source") == "auto" and int(row.get("disaster_event_id", 0)) == int(event_id)
        ]
        for module in PAIRED_MODULES
    }
    return {
        "event_id": event_id,
        "receipt": public_receipt(receipt),
        "auto_orders": {
            module: [
                {"id": row.get("id"), "status": row.get("status"), "receipt_status": row.get("receipt_status")}
                for row in rows
            ]
            for module, rows in orders.items()
        },
    }
