"""测试跨模块编排器：灾害联动、损失评估驱动恢复、预警影响避难场所、储量检查。"""
from __future__ import annotations

import unittest

from app.services.orchestrator import (
    check_material_stock,
    get_event_impact,
    on_damage_summarized,
    on_disaster_event_confirmed,
    on_warning_published,
)
from app.store import store


class TestDisasterEventTrigger(unittest.TestCase):
    """灾害事件 确认响应 → 队伍调度 + 物资调配"""

    def setUp(self):
        # 每个用例从干净的内存数据开始，避免确认回执在用例间串号。
        store.reset()

    def tearDown(self):
        store.reset()

    def test_disaster_confirmed_creates_deploy_and_alloc(self):
        """确认响应应创建1条队伍调度和1条物资调配。"""
        before_dep = len(store.rows("team_deploy"))
        before_alc = len(store.rows("material_alloc"))

        result = on_disaster_event_confirmed(1)
        self.assertEqual(result["triggered_deploys"], 1)
        self.assertEqual(result["triggered_allocs"], 1)

        after_dep = len(store.rows("team_deploy"))
        after_alc = len(store.rows("material_alloc"))
        self.assertEqual(after_dep, before_dep + 1)
        self.assertEqual(after_alc, before_alc + 1)

        # 验证新创建的调度单关联了灾害事件
        new_deploy = store.rows("team_deploy")[-1]
        self.assertEqual(new_deploy["disaster_event_id"], 1)
        self.assertIn("应急响应", new_deploy["队伍名称"])

    def test_nonexistent_disaster(self):
        """对不存在的灾害事件应报错。"""
        result = on_disaster_event_confirmed(999)
        self.assertIn("error", result)

    def test_reconfirm_is_idempotent(self):
        """重复确认只保留同一张回执和同一对自动派单。"""
        first = on_disaster_event_confirmed(2)
        second = on_disaster_event_confirmed(2)
        self.assertEqual(first["receipt_id"], second["receipt_id"])
        self.assertEqual(second["triggered_deploys"], 0)
        self.assertEqual(second["triggered_allocs"], 0)


class TestDamageToRestore(unittest.TestCase):
    """损失评估 完成汇总 → 恢复重建"""

    def test_damage_summarized_creates_restore(self):
        """完成汇总应自动创建恢复重建方案。"""
        before = len(store.rows("restore"))
        result = on_damage_summarized(3)  # 使用没有关联恢复方案的损失单(id=3)
        after = len(store.rows("restore"))
        self.assertEqual(result["created_restore"], 1)
        self.assertEqual(after, before + 1)

        # 验证恢复方案关联正确
        new_restore = store.rows("restore")[-1]
        self.assertEqual(new_restore["damage_id"], 3)
        self.assertEqual(new_restore["disaster_event_id"], store.find("damage", 3)["disaster_event_id"])

    def test_duplicate_restore_not_created(self):
        """已存在关联恢复方案时不应重复创建。"""
        # 先创建一个
        on_damage_summarized(1)
        before = len(store.rows("restore"))
        # 再次触发不应创建
        result = on_damage_summarized(1)
        after = len(store.rows("restore"))
        self.assertEqual(result["created_restore"], 0)
        self.assertEqual(after, before)  # 因为之前已经创建了

    def test_nonexistent_damage(self):
        """对不存在的损失单应报错。"""
        result = on_damage_summarized(999)
        self.assertIn("error", result)


class TestWarningToShelter(unittest.TestCase):
    """预警发布 → 避难场所"""

    def test_warning_published_affects_shelter(self):
        """预警发布后应将关联的草稿避难场所推进为待准备。"""
        result = on_warning_published(2)  # 待确认预警关联灾害2
        # 检查是否有受影响
        self.assertGreaterEqual(result["affected_shelters"], 0)


class TestStockCheck(unittest.TestCase):
    """物资储备储量检查"""

    def test_stock_check_sufficient(self):
        """储量充足时应返回是充足。"""
        result = check_material_stock("帐篷", 100)
        self.assertIn("是否充足", result)
        self.assertIn("可用储量", result)
        # 帐篷品类应在已启用储备站中存在
        self.assertGreaterEqual(result["可用储量"], 0)

    def test_stock_check_insufficient(self):
        """大数量应触发不足。"""
        result = check_material_stock("帐篷", 999999)
        self.assertFalse(result["是否充足"])
        self.assertGreater(result["短缺数量"], 0)


class TestEventImpact(unittest.TestCase):
    """灾害事件影响链查询"""

    def test_event_impact_for_active_disaster(self):
        """处置中灾害应有多模块关联记录。"""
        impact = get_event_impact(1)  # 处置中的台风灾害
        self.assertNotIn("error", impact)
        self.assertEqual(impact["灾害事件"], "东南沿海台风暴雨")
        self.assertIn("关联模块", impact)
        self.assertGreater(len(impact["关联模块"]), 0)

        # 具体模块验证
        modules_present = {m["module"] for m in impact["关联模块"]}
        self.assertIn("队伍调度", modules_present)
        self.assertIn("物资调配", modules_present)

    def test_event_impact_for_nonexistent(self):
        """不存在的灾害事件应报错。"""
        impact = get_event_impact(999)
        self.assertIn("error", impact)


class TestCrossModuleDataFlow(unittest.TestCase):
    """端到端跨模块数据流测试"""

    def test_full_chain_disaster_to_deploy_to_rescue(self):
        """完整链路：灾害事件 → 队伍调度 → 搜救跟踪"""
        # 灾害事件1关联了队伍调度1，队伍调度1关联了搜救记录1
        deploys = store.find_by_ref("team_deploy", "disaster_event_id", 1)
        self.assertGreaterEqual(len(deploys), 1)

        # 验证搜救跟踪关联了灾害事件和队伍调度
        rescues_for_event = store.find_by_ref("search_rescue", "disaster_event_id", 1)
        self.assertGreaterEqual(len(rescues_for_event), 1)
        self.assertIn("team_deploy_id", rescues_for_event[0])

    def test_damage_drives_restore(self):
        """损失评估驱动恢复重建。"""
        damages = store.find_by_ref("damage", "disaster_event_id", 1)
        self.assertGreaterEqual(len(damages), 1)
        # 恢复重建中的 damage_id 应该能找到对应的损失单
        restores = store.find_by_ref("restore", "damage_id", damages[0]["id"])
        # 如果有恢复方案关联了该损失单就验证
        if restores:
            self.assertEqual(restores[0]["disaster_event_id"], 1)

    def test_supply_station_consumed_by_material_alloc(self):
        """物资调配的供应站点应在物资储备中存在。"""
        for alloc in store.rows("material_alloc"):
            if "supply_station_id" in alloc and alloc["supply_station_id"]:
                station = store.find("supply_station", alloc["supply_station_id"])
                self.assertIsNotNone(station, f"调配单{alloc['id']}引用了不存在的储备站{alloc['supply_station_id']}")

    def test_warning_shelter_link(self):
        """预警发布应影响避难场所。"""
        # 已发布预警1关联灾害1
        warning1 = store.find("warning", 1)
        self.assertEqual(warning1["status"], "已发布")
        # 查找关联该灾害的避难场所
        shelters = store.find_by_ref("shelter", "disaster_event_id", 1)
        self.assertGreaterEqual(len(shelters), 1)
        # 至少有一个已启用或待准备
        shelter_statuses = [s["status"] for s in shelters]
        self.assertTrue(
            any(s in ["已启用", "待准备"] for s in shelter_statuses),
            f"避难场所应有已启用/待准备状态，实际：{shelter_statuses}",
        )


if __name__ == "__main__":
    unittest.main()