"""跨模块协同路由：确认回执、灾害影响链、物资储量检查。"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.schemas import ActionResult
from app.services import dispatch
from app.services.orchestrator import (
    check_material_stock,
    get_event_impact,
)
from app.store import store

router = APIRouter(prefix="/api/cross-module", tags=["跨模块协同"])


@router.get("/event-impact/{event_id}")
def read_event_impact(event_id: int) -> dict:
    """查询灾害事件对所有关联模块的影响。

    返回该灾害事件在队伍调度、物资调配、搜救跟踪、
    损失评估、恢复重建、避难场所等所有模块中的关联记录。
    """
    result = get_event_impact(event_id)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


@router.get("/dispatch-receipt/{event_id}")
def read_dispatch_receipt(event_id: int) -> dict:
    """按灾害事件找回这次响应的确认回执与成对自动派单。

    值班员确认按钮失去回音后重新打开事件，用这里确认是"办理中"还是"已受理"，
    并拿到回执 id 继续同一次操作。
    """
    if store_event_missing(event_id):
        raise HTTPException(status_code=404, detail="灾害事件不存在")
    return dispatch.dispatch_summary(event_id)


def store_event_missing(event_id: int) -> bool:
    return store.find("disaster_event", event_id) is None


@router.get("/dispatch-receipt/id/{receipt_id}")
def read_receipt(receipt_id: int) -> dict:
    receipt = dispatch.find_receipt(receipt_id)
    view = dispatch.public_receipt(receipt)
    if view is None:
        raise HTTPException(status_code=404, detail=f"确认回执 {receipt_id} 不存在")
    return view


@router.post("/dispatch-receipt/{receipt_id}/retry", response_model=ActionResult)
def retry_dispatch_receipt(receipt_id: int) -> ActionResult:
    """凭原回执重试同一次确认，只补齐缺失的一侧。"""
    result = dispatch.retry_receipt(receipt_id)
    return ActionResult(
        ok=bool(result.get("ok")),
        message=result.get("message", ""),
        entry=result.get("receipt"),
        receipt=result.get("receipt"),
    )


@router.get("/stock-check")
def read_stock_check(
    material_name: str = Query(..., description="物资名称"),
    quantity: int = Query(..., ge=0, description="需求数量"),
) -> dict:
    """检查物资储备站储量是否满足调配需求。

    物资调配消费物资储备数据：汇总所有已启用储备站中
    匹配物资的储量总量，判断是否满足调配需求。
    """
    return check_material_stock(material_name, quantity)
