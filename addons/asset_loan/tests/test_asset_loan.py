from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestAssetLoan(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.now = fields.Datetime.now()
        borrower_group = cls.env.ref("asset_loan.group_asset_loan_user")
        manager_group = cls.env.ref("asset_loan.group_asset_loan_manager")
        cls.borrower = cls.env["res.users"].create(
            {"name": "Budi Borrower", "login": "budi", "group_ids": [(6, 0, borrower_group.ids)]}
        )
        cls.other_borrower = cls.env["res.users"].create(
            {"name": "Sari Borrower", "login": "sari", "group_ids": [(6, 0, borrower_group.ids)]}
        )
        cls.manager = cls.env["res.users"].create(
            {"name": "Maya Manager", "login": "maya", "group_ids": [(6, 0, manager_group.ids)]}
        )
        cls.laptop = cls.env["maintenance.equipment"].create(
            {"name": "ThinkPad X1", "serial_no": "TP-0001", "is_loanable": True}
        )
        cls.server = cls.env["maintenance.equipment"].create({"name": "Server Rack"})

    def _loan(self, user=None, **vals):
        values = {
            "equipment_id": self.laptop.id,
            "borrower_id": (user or self.borrower).id,
            "purpose": "Client visit",
            "date_start": self.now + timedelta(days=1),
            "date_due": self.now + timedelta(days=3),
        }
        values.update(vals)
        return self.env["asset.loan"].with_user(user or self.borrower).create(values)

    def _as(self, loan, user):
        return loan.with_user(user)

    def test_reference_comes_from_the_sequence(self):
        loan = self._loan()
        self.assertTrue(loan.name.startswith("LOAN/"))
        self.assertNotEqual(loan.name, self._loan(date_start=self.now + timedelta(days=5), date_due=self.now + timedelta(days=6)).name)

    def test_full_workflow(self):
        loan = self._loan()
        self.assertEqual(loan.state, "draft")
        self.assertEqual(self.laptop.loan_status, "available")

        loan.action_submit()
        self.assertEqual(loan.state, "requested")
        self.assertEqual(self.laptop.loan_status, "reserved")
        approval = loan.activity_ids.filtered(
            lambda a: a.activity_type_id == self.env.ref("asset_loan.mail_activity_type_loan_approval")
        )
        self.assertIn(self.manager, approval.user_id)

        self._as(loan, self.manager).action_approve()
        self.assertEqual(loan.state, "approved")
        self.assertEqual(loan.approver_id, self.manager)
        self.assertFalse(loan.activity_ids)

        self._as(loan, self.manager).action_hand_over()
        self.assertEqual(loan.state, "on_loan")
        self.assertTrue(loan.date_handed_over)
        self.assertEqual(self.laptop.loan_status, "on_loan")
        self.assertEqual(self.laptop.current_borrower_id, self.borrower)

        wizard = Form(self.env["asset.loan.return.wizard"].with_user(self.manager).with_context(default_loan_id=loan.id))
        wizard.condition = "good"
        wizard.save().action_confirm()
        self.assertEqual(loan.state, "returned")
        self.assertEqual(loan.return_condition, "good")
        self.assertFalse(loan.maintenance_request_id)
        self.assertEqual(self.laptop.loan_status, "available")
        self.assertEqual(self.laptop.loan_count, 1)

    def test_borrower_cannot_approve_or_hand_over(self):
        loan = self._loan()
        loan.action_submit()
        with self.assertRaises(AccessError):
            loan.action_approve()
        with self.assertRaises(AccessError):
            loan.action_reject()
        self._as(loan, self.manager).action_approve()
        with self.assertRaises(AccessError):
            loan.action_hand_over()

    def test_borrowers_only_see_their_own_loans(self):
        mine = self._loan()
        theirs = self._loan(user=self.other_borrower, date_start=self.now + timedelta(days=10), date_due=self.now + timedelta(days=11))
        visible = self.env["asset.loan"].with_user(self.borrower).search([])
        self.assertIn(mine, visible)
        self.assertNotIn(theirs, visible)
        self.assertEqual(self.env["asset.loan"].with_user(self.manager).search_count([("id", "in", (mine | theirs).ids)]), 2)

    def test_steps_must_follow_the_workflow(self):
        loan = self._loan()
        with self.assertRaises(UserError):
            self._as(loan, self.manager).action_approve()
        with self.assertRaises(UserError):
            self._as(loan, self.manager).action_hand_over()
        with self.assertRaises(UserError):
            loan.action_reset_to_draft()

    def test_return_date_must_follow_borrow_date(self):
        with self.assertRaises(ValidationError):
            self._loan(date_due=self.now)

    def test_only_loanable_assets_can_be_borrowed(self):
        with self.assertRaises(ValidationError):
            self._loan(equipment_id=self.server.id)

    def test_an_asset_cannot_be_booked_twice_for_the_same_period(self):
        first = self._loan()
        first.action_submit()
        with self.assertRaises(ValidationError):
            self._loan(user=self.other_borrower, date_start=self.now + timedelta(days=2), date_due=self.now + timedelta(days=4)).action_submit()
        later = self._loan(user=self.other_borrower, date_start=self.now + timedelta(days=3, hours=1), date_due=self.now + timedelta(days=5))
        later.action_submit()
        self.assertEqual(later.state, "requested")

    def test_drafts_do_not_block_other_bookings(self):
        self._loan()
        other = self._loan(user=self.other_borrower)
        other.action_submit()
        self.assertEqual(other.state, "requested")

    def test_reject_with_a_reason(self):
        loan = self._loan()
        loan.action_submit()
        action = self._as(loan, self.manager).action_reject()
        self.assertEqual(action["res_model"], "asset.loan.reject.wizard")
        wizard = self.env["asset.loan.reject.wizard"].with_user(self.manager).create(
            {"loan_ids": [(6, 0, loan.ids)], "reason": "Needed for the audit that week."}
        )
        wizard.action_confirm()
        self.assertEqual(loan.state, "rejected")
        self.assertEqual(loan.rejection_reason, "Needed for the audit that week.")
        self.assertFalse(loan.activity_ids)
        self.assertIn("Needed for the audit", loan.message_ids[0].body)
        loan.action_reset_to_draft()
        self.assertEqual(loan.state, "draft")
        self.assertFalse(loan.rejection_reason)

    def test_damaged_return_opens_a_maintenance_request(self):
        loan = self._loan()
        loan.action_submit()
        self._as(loan, self.manager).action_approve()
        self._as(loan, self.manager).action_hand_over()
        self.env["asset.loan.return.wizard"].with_user(self.manager).create(
            {"loan_id": loan.id, "condition": "damaged", "note": "Cracked screen."}
        ).action_confirm()
        request = loan.maintenance_request_id
        self.assertTrue(request)
        self.assertEqual(request.equipment_id, self.laptop)
        self.assertEqual(request.maintenance_type, "corrective")
        self.assertIn(loan.name, request.name)
        action = loan.action_open_maintenance_request()
        self.assertEqual(action["res_id"], request.id)

    def test_cancel_is_for_the_borrower_or_a_manager(self):
        loan = self._loan()
        loan.action_submit()
        with self.assertRaises(AccessError):
            loan.with_user(self.other_borrower).sudo(False).action_cancel()
        loan.action_cancel()
        self.assertEqual(loan.state, "cancelled")
        self.assertFalse(loan.activity_ids)

    def test_only_drafts_and_cancelled_loans_can_be_deleted(self):
        loan = self._loan()
        loan.action_submit()
        with self.assertRaises(UserError):
            loan.sudo().unlink()
        loan.action_cancel()
        loan.unlink()
        self.assertFalse(loan.exists())

    def test_overdue_loans_get_a_reminder_once(self):
        loan = self._loan(date_start=self.now - timedelta(days=5), date_due=self.now - timedelta(days=1))
        loan.action_submit()
        self._as(loan, self.manager).action_approve()
        self._as(loan, self.manager).action_hand_over()
        self.assertTrue(loan.is_overdue)
        self.assertIn(loan, self.env["asset.loan"].search([("is_overdue", "=", True)]))
        self.assertNotIn(loan, self.env["asset.loan"].search([("is_overdue", "=", False)]))

        overdue_type = self.env.ref("asset_loan.mail_activity_type_loan_overdue")
        self.env["asset.loan"]._cron_remind_overdue_loans()
        self.env["asset.loan"]._cron_remind_overdue_loans()
        reminders = loan.activity_ids.filtered(lambda a: a.activity_type_id == overdue_type)
        self.assertEqual(len(reminders), 1)
        self.assertEqual(reminders.user_id, self.borrower)

        self.env["asset.loan.return.wizard"].with_user(self.manager).create(
            {"loan_id": loan.id, "condition": "good"}
        ).action_confirm()
        self.assertFalse(loan.is_overdue)
        self.assertFalse(loan.activity_ids)

    def test_duration_counts_both_ends(self):
        loan = self._loan(date_start=self.now, date_due=self.now + timedelta(days=2))
        self.assertEqual(loan.duration_days, 3)

    def test_equipment_smart_button_opens_its_loans(self):
        self._loan()
        action = self.laptop.action_view_loans()
        self.assertEqual(action["res_model"], "asset.loan")
        self.assertIn(("equipment_id", "=", self.laptop.id), action["domain"])
        self.assertEqual(self.server.loan_status, "unavailable")

    def test_hand_over_receipt_renders(self):
        loan = self._loan()
        html, _ = self.env["ir.actions.report"]._render_qweb_html("asset_loan.action_report_asset_loan", loan.ids)
        self.assertIn(b"Asset Hand-over Receipt", html)
        self.assertIn(b"ThinkPad X1", html)
