"""跨模块协同编排：灾害事件触发队伍调度、物资调配等联动。

数据流：
- 灾害事件 确认响应 → 自动关联 队伍调度、物资调配
- 损失评估 完成汇总 → 驱动 恢复重建 方案创建
- 预警发布 已发布 → 影响 避难场所 启用状态
- 物资调配 消费物资储备储量数据
"""
from __future__ import annotations

from typing import Any

from app.store import store


def _next_id(module: str) -> int:
    rows = store.rows(module)
    return max((int(row.get("id", 0)) for row in rows), default=0) + 1


def on_disaster_event_confirmed(event_id: int) -> dict[str, Any]:
    """灾害事件确认响应后的跨模块联动。

    1. 创建关联的队伍调度单
    2. 创建关联的物资调配单
    """
    event = store.find("disaster_event", event_id)
    if event is None:
        return {"triggered_deploys": 0, "triggered_allocs": 0, "error": "灾害事件不存在"}

    results: dict[str, Any] = {"triggered_deploys": 0, "triggered_allocs": 0}

    # Step 1: 创建队伍调度单（关联灾害事件）
    deploy_id = _next_id("team_deploy")
    deploy = {
        "id": deploy_id,
        "disaster_event_id": event_id,
        "队伍名称": f"应急响应队-{event.get('灾害名称', '')}",
        "出动人数": 30,
        "装备清单": "标准应急救援装备",
        "出动时间": event.get("发生时间", ""),
        "目标区域": event.get("发生地点", ""),
        "负责人": "自动调度",
        "调度状态": "草稿",
        "status": "草稿",
        "pending": True,
        "abnormal": False,
    }
    store.rows("team_deploy").append(deploy)
    results["triggered_deploys"] = 1

    # Step 2: 创建物资调配单（关联灾害事件）
    alloc_id = _next_id("material_alloc")
    alloc = {
        "id": alloc_id,
        "disaster_event_id": event_id,
        "物资名称": "应急物资包",
        "调配数量": 500,
        "来源站点": "就近储备站",
        "目标地点": event.get("发生地点", ""),
        "调配时间": event.get("发生时间", ""),
        "接收单位": "应急管理局",
        "调配状态": "草稿",
        "status": "草稿",
        "pending": True,
        "abnormal": False,
    }
    store.rows("material_alloc").append(alloc)
    results["triggered_allocs"] = 1

    return results


def on_damage_summarized(damage_id: int) -> dict[str, Any]:
    """损失评估完成汇总后驱动恢复重建方案创建。

    基于损失评估的区域和类型自动创建对应的恢复重建方案。
    """
    damage = store.find("damage", damage_id)
    if damage is None:
        return {"created_restore": 0, "error": "损失单不存在"}

    # 检查是否已有对应恢复方案
    existing = [r for r in store.rows("restore") if r.get("damage_id") == damage_id]
    if existing:
        return {"created_restore": 0, "message": f"已存在关联恢复重建方案（id={existing[0]['id']}）"}

    # 生成方案编号
    scheme_no = f"REST-AUTO-{damage_id:04d}"
    restore_id = _next_id("restore")
    restore = {
        "id": restore_id,
        "disaster_event_id": damage.get("disaster_event_id"),
        "damage_id": damage_id,
        "方案编号": scheme_no,
        "重建区域": damage.get("评估区域", ""),
        "重建内容": f"修复{damage.get('评估对象', '受灾')}的{damage.get('损失类型', '基础设施')}",
        "预计周期": "3个月",
        "责任人": "自动分配",
        "实施情况": "方案待审批",
        "方案状态": "草稿",
        "status": "草稿",
        "pending": True,
        "abnormal": False,
    }
    store.rows("restore").append(restore)
    return {"created_restore": 1, "restore_id": restore_id, "方案编号": scheme_no}


def on_warning_published(warning_id: int) -> dict[str, Any]:
    """预警发布后影响避难场所启用状态。

    找到同灾害事件的避难场所，将其状态从草稿推进为待准备。
    """
    warning = store.find("warning", warning_id)
    if warning is None:
        return {"affected_shelters": 0, "error": "预警不存在"}

    disaster_id = warning.get("disaster_event_id")
    if disaster_id is None:
        return {"affected_shelters": 0, "error": "预警未关联灾害事件"}

    affected = 0
    for shelter in store.rows("shelter"):
        if shelter.get("disaster_event_id") == disaster_id and shelter.get("status") == "草稿":
            shelter["status"] = "待准备"
            shelter["pending"] = True
            shelter["warning_id"] = warning_id
            affected += 1

    return {"affected_shelters": affected, "预警编号": warning.get("预警编号")}


def check_material_stock(material_name: str, quantity: int) -> dict[str, Any]:
    """检查物资储备站储量是否满足调配需求。

    物资调配消费物资储备数据：计算可用储量总和。
    """
    available = 0
    stations = []
    for station in store.rows("supply_station"):
        if station.get("status") == "已启用" and material_name and material_name in str(station.get("物资品类", "")):
            stock = int(station.get("现存数量", 0))
            available += stock
            stations.append({
                "站点名称": station.get("站点名称"),
                "现存数量": stock,
            })

    sufficient = available >= quantity
    return {
        "请求数量": quantity,
        "可用储量": available,
        "是否充足": sufficient,
        "匹配站点": stations,
        "短缺数量": max(0, quantity - available) if not sufficient else 0,
    }


def get_event_impact(event_id: int) -> dict[str, Any]:
    """查询灾害事件对整个系统的影响范围。

    返回所有关联模块的数据摘要：队伍调度、物资调配、搜救跟踪、
    损失评估、恢复重建等。
    """
    event = store.find("disaster_event", event_id)
    if event is None:
        return {"error": "灾害事件不存在"}

    modules = [
        ("team_deploy", "队伍调度", "队伍名称"),
        ("material_alloc", "物资调配", "物资名称"),
        ("search_rescue", "搜救跟踪", "搜救区域"),
        ("first_aid", "医疗救治", "伤者姓名"),
        ("comm_tower", "通信保障", "站点位置"),
        ("affiliate", "灾民安置", "安置点名称"),
        ("damage", "损失评估", "评估区域"),
        ("restore", "恢复重建", "重建区域"),
        ("volunteer", "志愿者调配", "姓名"),
        ("warning", "预警发布", "预警类型"),
        ("patrol", "区域巡逻", "巡逻区域"),
        ("donation", "社会捐赠", "捐赠方"),
        ("shelter", "避难场所", "场所名称"),
        ("transport", "交通调度", "车辆编号"),
        ("aftermath", "善后工作", "涉及家庭"),
        ("training", "演练管理", "演练主题"),
        ("tech_support", "技术支撑", "技术类型"),
        ("liaison", "对外联络", "联络对象"),
    ]

    result: dict[str, Any] = {
        "灾害事件": event.get("灾害名称"),
        "事件状态": event.get("status"),
        "发生地点": event.get("发生地点"),
        "影响范围": event.get("影响范围"),
        "关联模块": [],
    }

    for module_key, module_name, label_field in modules:
        related = []
        for row in store.rows(module_key):
            if row.get("disaster_event_id") == event_id:
                related.append({
                    "id": row.get("id"),
                    "模块": module_name,
                    "标识": row.get(label_field),
                    "状态": row.get("status"),
                    "待处理": row.get("pending"),
                    "异常": row.get("abnormal"),
                })
        if related:
            result["关联模块"].append({
                "module": module_name,
                "count": len(related),
                "entries": related,
            })

    result["总关联记录数"] = sum(m["count"] for m in result["关联模块"])
    return result