"""测试内存数据仓库：模块查询、跨模块引用、概览。"""
from __future__ import annotations

import unittest

from app.store import store


class TestStore(unittest.TestCase):
    def test_module_names(self):
        """应包含所有20个业务模块。"""
        names = store.module_names()
        self.assertIn("disaster_event", names)
        self.assertIn("team_deploy", names)
        self.assertIn("material_alloc", names)
        self.assertIn("search_rescue", names)
        self.assertIn("supply_station", names)
        self.assertIn("first_aid", names)
        self.assertIn("comm_tower", names)
        self.assertIn("affiliate", names)
        self.assertIn("damage", names)
        self.assertIn("restore", names)
        self.assertIn("volunteer", names)
        self.assertIn("warning", names)
        self.assertIn("patrol", names)
        self.assertIn("donation", names)
        self.assertIn("shelter", names)
        self.assertIn("transport", names)
        self.assertIn("aftermath", names)
        self.assertIn("training", names)
        self.assertIn("tech_support", names)
        self.assertIn("liaison", names)

    def test_seed_data_has_realistic_values(self):
        """种子数据应有真实含义的字段值，而不仅是样例N模板。"""
        event = store.find("disaster_event", 1)
        self.assertIsNotNone(event)
        self.assertEqual(event["灾害名称"], "东南沿海台风暴雨")
        self.assertEqual(event["发生地点"], "福建省沿海区域")
        self.assertNotIn("样例", event["灾害名称"])

    def test_cross_module_references(self):
        """种子数据中的跨模块引用字段应存在。"""
        deploy = store.find("team_deploy", 1)
        self.assertIn("disaster_event_id", deploy)
        self.assertEqual(deploy["disaster_event_id"], 1)

        rescue = store.find("search_rescue", 1)
        self.assertIn("disaster_event_id", rescue)
        self.assertIn("team_deploy_id", rescue)

    def test_find_by_ref(self):
        """应按引用字段查找关联记录。"""
        results = store.find_by_ref("team_deploy", "disaster_event_id", 1)
        self.assertGreaterEqual(len(results), 1)
        self.assertEqual(results[0]["disaster_event_id"], 1)

        results = store.find_by_ref("non_existent", "disaster_event_id", 1)
        self.assertEqual(len(results), 0)

    def test_overview(self):
        """概览应包含卡片和模块摘要。"""
        ov = store.overview()
        self.assertIn("cards", ov)
        self.assertIn("modules", ov)
        cards = ov["cards"]
        self.assertGreaterEqual(len(cards), 4)
        modules = ov["modules"]
        self.assertEqual(len(modules), 20)

    def test_summarize(self):
        """模块摘要应给出正确的状态分布。"""
        summary = store.summarize("disaster_event")
        self.assertIn("total", summary)
        self.assertEqual(summary["total"], 4)
        self.assertIn("by_status", summary)
        self.assertIn("处置中", summary["by_status"])

    def test_find_nonexistent(self):
        """对不存在的记录应返回 None。"""
        result = store.find("disaster_event", 999)
        self.assertIsNone(result)

    def test_status_values_are_valid(self):
        """每个模块的记录的status字段应在允许的状态范围内。"""
        expected_statuses = {
            "disaster_event": ["草稿", "待响应", "处置中", "已解除"],
            "team_deploy": ["草稿", "待确认", "已出动", "已归建"],
            "material_alloc": ["草稿", "待审批", "运输中", "已签收"],
            "search_rescue": ["草稿", "搜救中", "待确认", "已完成"],
            "supply_station": ["草稿", "待审批", "已启用", "已封存"],
            "first_aid": ["草稿", "待确认", "已转送", "已出院"],
            "comm_tower": ["草稿", "待架设", "运行中", "已拆除"],
            "affiliate": ["草稿", "待确认", "已启用", "已撤离"],
            "damage": ["草稿", "待上报", "已评估", "已汇总"],
            "restore": ["草稿", "待审批", "施工中", "已竣工"],
            "volunteer": ["草稿", "待到岗", "在岗中", "已撤离"],
            "warning": ["草稿", "待确认", "已发布", "已解除"],
            "patrol": ["草稿", "待签认", "已处置", "已复查"],
            "donation": ["草稿", "待审批", "已分配", "已结清"],
            "shelter": ["草稿", "待准备", "已启用", "已关闭"],
            "transport": ["草稿", "待确认", "运输中", "已完成"],
            "aftermath": ["草稿", "跟踪中", "待结案", "已结案"],
            "training": ["草稿", "待反馈", "已总结", "已改进"],
            "tech_support": ["草稿", "待确认", "运行中", "已撤出"],
            "liaison": ["草稿", "联络中", "待回复", "已闭环"],
        }
        for module, valid_statuses in expected_statuses.items():
            for row in store.rows(module):
                self.assertIn(
                    row.get("status"),
                    valid_statuses,
                    f"模块 {module} 记录 {row.get('id')} 的状态 {row.get('status')} 不合法",
                )


if __name__ == "__main__":
    unittest.main()