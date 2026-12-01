"""确认回执与自动派单：幂等、中断续办、凭回执执行、解除灾害撤回。"""
from __future__ import annotations

import unittest

from app.services import dispatch, service_for
from app.store import store


class ReceiptTestCase(unittest.TestCase):
    def setUp(self) -> None:
        store.reset()

    def tearDown(self) -> None:
        store.reset()

    def action(self, module: str, entry_id: int, action: str, receipt_id: int | None = None):
        return service_for(module).run_action(entry_id, action, receipt_id=receipt_id)

    def auto_orders(self, module: str, event_id: int) -> list[dict]:
        return [
            row for row in store.rows(module)
            if row.get("source") == "auto" and row.get("disaster_event_id") == event_id
        ]


class TestIdempotentConfirmation(ReceiptTestCase):
    def test_repeated_confirmation_creates_one_pair(self):
        first = dispatch.confirm_response(2)
        second = dispatch.confirm_response(2)
        third = dispatch.confirm_response(2)

        self.assertEqual(first["status"], dispatch.RECEIPT_ACCEPTED)
        self.assertEqual(first["receipt_id"], second["receipt_id"])
        self.assertEqual(first["receipt_id"], third["receipt_id"])
        self.assertEqual(len(self.auto_orders("team_deploy", 2)), 1)
        self.assertEqual(len(self.auto_orders("material_alloc", 2)), 1)
        self.assertEqual(second["triggered_deploys"], 0)
        self.assertEqual(second["triggered_allocs"], 0)

    def test_event_action_binds_receipt_and_marks_event(self):
        entry, message, receipt = self.action("disaster_event", 2, "确认响应")
        self.assertIsNotNone(entry)
        self.assertEqual(entry["status"], "处置中")
        self.assertEqual(entry["receipt_id"], receipt["receipt_id"])
        self.assertIn("已受理", message)

    def test_manual_orders_are_untouched(self):
        manual_team = [
            row for row in store.rows("team_deploy")
            if row.get("disaster_event_id") == 2 and row.get("source") == "manual"
        ]
        manual_alloc = [
            row for row in store.rows("material_alloc")
            if row.get("disaster_event_id") == 2 and row.get("source") == "manual"
        ]
        self.assertEqual(len(manual_team), 1)
        self.assertEqual(len(manual_alloc), 1)

        dispatch.confirm_response(2)

        # 手工单保持原样，不盖回执、不配对。
        self.assertEqual(manual_team[0]["status"], "草稿")
        self.assertIsNone(manual_team[0]["dispatch_receipt_id"])
        self.assertEqual(manual_alloc[0]["status"], "草稿")
        # 手工单仍可单独办理。
        allowed, _ = dispatch.team_departure_status(manual_team[0])
        self.assertTrue(allowed)


class TestInterruptedConfirmation(ReceiptTestCase):
    def test_interrupted_after_team_order_can_be_resumed(self):
        first = dispatch.confirm_response(2, interrupt_after="team_deploy")
        self.assertEqual(first["status"], dispatch.RECEIPT_IN_PROGRESS)
        self.assertIsNotNone(first["team_deploy_id"])
        self.assertIsNone(first["material_alloc_id"])
        self.assertEqual(len(self.auto_orders("team_deploy", 2)), 1)
        self.assertEqual(len(self.auto_orders("material_alloc", 2)), 0)

        # 队员拿到队伍单也不能先出动。
        team = store.find("team_deploy", first["team_deploy_id"])
        allowed, reason = dispatch.team_departure_status(team)
        self.assertFalse(allowed)
        self.assertIn("办理中", reason)

        # 接班员凭原回执续办，只补物资单。
        resumed = dispatch.retry_receipt(first["receipt_id"])
        self.assertEqual(resumed["status"], dispatch.RECEIPT_ACCEPTED)
        self.assertEqual(resumed["receipt_id"], first["receipt_id"])
        self.assertEqual(resumed["triggered_deploys"], 0)
        self.assertEqual(resumed["triggered_allocs"], 1)
        self.assertEqual(len(self.auto_orders("team_deploy", 2)), 1)
        self.assertEqual(len(self.auto_orders("material_alloc", 2)), 1)

    def test_ack_lost_after_both_orders(self):
        first = dispatch.confirm_response(2, interrupt_after="ack")
        self.assertEqual(first["status"], dispatch.RECEIPT_IN_PROGRESS)
        self.assertEqual(len(self.auto_orders("team_deploy", 2)), 1)
        self.assertEqual(len(self.auto_orders("material_alloc", 2)), 1)

        # 两个班组同时重试，不会多建单。
        dispatch.retry_receipt(first["receipt_id"])
        dispatch.retry_receipt(first["receipt_id"])
        self.assertEqual(len(self.auto_orders("team_deploy", 2)), 1)
        self.assertEqual(len(self.auto_orders("material_alloc", 2)), 1)

        view = dispatch.public_receipt(dispatch.find_receipt(first["receipt_id"]))
        self.assertTrue(view["accepted"])
        self.assertIsNone(view["mismatch_side"])

    def test_reopening_event_finds_receipt_state(self):
        first = dispatch.confirm_response(2, interrupt_after="team_deploy")
        summary = dispatch.dispatch_summary(2)
        self.assertEqual(summary["receipt"]["status"], dispatch.RECEIPT_IN_PROGRESS)
        self.assertIn("material_alloc", summary["receipt"]["missing_sides"])

        dispatch.retry_receipt(first["receipt_id"])
        summary = dispatch.dispatch_summary(2)
        self.assertEqual(summary["receipt"]["status"], dispatch.RECEIPT_ACCEPTED)
        self.assertEqual(summary["receipt"]["missing_sides"], [])


class TestReceiptGatedExecution(ReceiptTestCase):
    def test_team_can_depart_only_with_accepted_receipt(self):
        first = dispatch.confirm_response(2)
        team_id = first["team_deploy_id"]
        receipt_id = first["receipt_id"]

        blocked, _, _ = self.action("team_deploy", team_id, "确认出动", receipt_id=999)
        self.assertIsNone(blocked)

        ok, _, receipt = self.action("team_deploy", team_id, "确认出动", receipt_id=receipt_id)
        self.assertIsNotNone(ok)
        self.assertEqual(ok["status"], "已出动")
        self.assertEqual(receipt["receipt_id"], receipt_id)

    def test_material_uses_same_receipt(self):
        first = dispatch.confirm_response(2)
        receipt_id = first["receipt_id"]

        ok, _, receipt = self.action(
            "material_alloc", first["material_alloc_id"], "审批调配", receipt_id=receipt_id)
        self.assertIsNotNone(ok)
        self.assertEqual(ok["status"], "运输中")

        # 用另一张回执（不匹配）不能重复审批，也不能挪用到别的单。
        other = dispatch.confirm_response(3)
        second_team_id = other["material_alloc_id"]
        blocked, message, _ = self.action(
            "material_alloc", second_team_id, "审批调配",
            receipt_id=first["receipt_id"])
        self.assertIsNone(blocked)
        self.assertIn("不匹配", message)

    def test_one_ready_side_cannot_execute_alone(self):
        first = dispatch.confirm_response(2)
        team = store.find("team_deploy", first["team_deploy_id"])
        material = store.find("material_alloc", first["material_alloc_id"])

        # 只有队伍单准备好：物资单仍待审批（就绪），队伍可出动；
        # 但把物资单强制变为未就绪后，队伍不能出动。
        material["status"] = "草稿"
        allowed, reason = dispatch.team_departure_status(team)
        self.assertFalse(allowed)
        self.assertIn("尚未就绪", reason)

        material["status"] = "待审批"
        team["status"] = "草稿"
        allowed, reason = dispatch.material_approval_status(material)
        self.assertFalse(allowed)
        self.assertIn("尚未就绪", reason)


class TestReleaseWithdrawsUnstarted(ReceiptTestCase):
    def test_release_withdraws_unstarted_and_keeps_executed(self):
        first = dispatch.confirm_response(2)
        receipt_id = first["receipt_id"]
        team_id = first["team_deploy_id"]
        material_id = first["material_alloc_id"]

        # 只执行队伍一侧。
        self.action("team_deploy", team_id, "确认出动", receipt_id=receipt_id)

        entry, message, receipt = self.action("disaster_event", 2, "解除灾害")
        self.assertIsNotNone(entry)
        self.assertEqual(entry["status"], "已解除")
        self.assertIn("撤回", message)

        team = store.find("team_deploy", team_id)
        material = store.find("material_alloc", material_id)
        self.assertEqual(team["status"], "已出动")
        self.assertEqual(material["status"], dispatch.ORDER_WITHDRAWN)
        self.assertTrue(material["withdrawn"])
        self.assertIn("material_alloc", receipt["withdrawn_sides"])

        # 已执行一侧仍可按原单归建；未发货一侧失去办理资格。
        returned, _, _ = self.action("team_deploy", team_id, "执行归建")
        self.assertIsNotNone(returned)
        self.assertEqual(returned["status"], "已归建")
        blocked, _, _ = self.action(
            "material_alloc", material_id, "审批调配", receipt_id=receipt_id)
        self.assertIsNone(blocked)

    def test_release_before_any_execution_withdraws_both(self):
        dispatch.confirm_response(2)
        _, message, receipt = self.action("disaster_event", 2, "解除灾害")
        self.assertEqual(receipt["withdrawn_sides"], ["team_deploy", "material_alloc"])
        self.assertIn("撤回", message)

    def test_all_executed_orders_sign_after_release(self):
        first = dispatch.confirm_response(2)
        rid = first["receipt_id"]
        self.action("team_deploy", first["team_deploy_id"], "确认出动", receipt_id=rid)
        self.action("material_alloc", first["material_alloc_id"], "审批调配", receipt_id=rid)
        receipt = self.action("disaster_event", 2, "解除灾害")[2]
        self.assertEqual(receipt["withdrawn_sides"], [])

        self.assertIsNotNone(self.action("team_deploy", first["team_deploy_id"], "执行归建")[0])
        self.assertIsNotNone(self.action("material_alloc", first["material_alloc_id"], "确认签收")[0])


class TestReceiptMismatchDetection(ReceiptTestCase):
    def test_mismatched_order_reported_from_receipt(self):
        first = dispatch.confirm_response(2)
        material = store.find("material_alloc", first["material_alloc_id"])
        material["receipt_status"] = dispatch.RECEIPT_IN_PROGRESS

        view = dispatch.public_receipt(dispatch.find_receipt(first["receipt_id"]))
        self.assertEqual(view["mismatch_side"], "material_alloc")

    def test_crossed_pair_reported(self):
        first = dispatch.confirm_response(2)
        team = store.find("team_deploy", first["team_deploy_id"])
        team["paired_order_id"] = 999  # 指向了别的单

        view = dispatch.public_receipt(dispatch.find_receipt(first["receipt_id"]))
        self.assertEqual(view["mismatch_side"], "team_deploy")

    def test_receipt_lookup_from_both_orders(self):
        first = dispatch.confirm_response(2)
        team_view = dispatch.receipt_view_for_order(
            store.find("team_deploy", first["team_deploy_id"]))
        material_view = dispatch.receipt_view_for_order(
            store.find("material_alloc", first["material_alloc_id"]))
        self.assertEqual(team_view["receipt_id"], material_view["receipt_id"])
        self.assertEqual(team_view["team_deploy_id"], first["team_deploy_id"])
        self.assertEqual(material_view["material_alloc_id"], first["material_alloc_id"])


class TestSingleActiveDisasterScenario(ReceiptTestCase):
    """台风事件：保留手工单，模拟确认中断并重复提交，最终只有一对自动派单。"""

    def test_typhoon_event_keeps_manual_and_one_auto_pair(self):
        event_id = 1
        manual_team = len([
            r for r in store.rows("team_deploy")
            if r.get("disaster_event_id") == event_id and r.get("source") == "manual"])
        self.assertGreaterEqual(manual_team, 1)

        dispatch.confirm_response(event_id, interrupt_after="team_deploy")
        dispatch.confirm_response(event_id)
        dispatch.confirm_response(event_id)

        auto_team = self.auto_orders("team_deploy", event_id)
        auto_alloc = self.auto_orders("material_alloc", event_id)
        self.assertEqual(len(auto_team), 1)
        self.assertEqual(len(auto_alloc), 1)
        self.assertEqual(auto_team[0]["paired_order_id"], auto_alloc[0]["id"])

        # 手工单仍在且不受影响。
        manual = [
            r for r in store.rows("team_deploy")
            if r.get("disaster_event_id") == event_id and r.get("source") == "manual"]
        self.assertEqual(len(manual), manual_team)
        self.assertIsNone(manual[0]["dispatch_receipt_id"])


if __name__ == "__main__":
    unittest.main()
