from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.fields import Domain

ACTIVE_STATES = ("requested", "approved", "on_loan")
MANAGER_GROUP = "asset_loan.group_asset_loan_manager"
APPROVAL_ACTIVITY = "asset_loan.mail_activity_type_loan_approval"
OVERDUE_ACTIVITY = "asset_loan.mail_activity_type_loan_overdue"


class AssetLoan(models.Model):
    _name = "asset.loan"
    _description = "Asset Loan"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date_start desc, id desc"
    _check_company_auto = True

    name = fields.Char(string="Reference", required=True, copy=False, readonly=True, default=lambda self: _("New"))
    equipment_id = fields.Many2one(
        "maintenance.equipment",
        string="Asset",
        required=True,
        tracking=True,
        check_company=True,
        domain="[('is_loanable', '=', True)]",
    )
    category_id = fields.Many2one(related="equipment_id.category_id", store=True, string="Category")
    serial_no = fields.Char(related="equipment_id.serial_no", string="Serial Number")
    borrower_id = fields.Many2one(
        "res.users",
        string="Borrower",
        required=True,
        tracking=True,
        default=lambda self: self.env.user,
    )
    approver_id = fields.Many2one("res.users", string="Approved By", readonly=True, copy=False, tracking=True)
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    purpose = fields.Text(required=True)
    date_start = fields.Datetime(string="Borrow From", required=True, tracking=True, default=fields.Datetime.now)
    date_due = fields.Datetime(
        string="Return By",
        required=True,
        tracking=True,
        default=lambda self: fields.Datetime.now() + timedelta(days=3),
    )
    date_handed_over = fields.Datetime(string="Handed Over On", readonly=True, copy=False)
    date_returned = fields.Datetime(string="Returned On", readonly=True, copy=False)
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("requested", "Requested"),
            ("approved", "Approved"),
            ("on_loan", "On Loan"),
            ("returned", "Returned"),
            ("rejected", "Rejected"),
            ("cancelled", "Cancelled"),
        ],
        string="Status",
        required=True,
        default="draft",
        copy=False,
        tracking=True,
        group_expand=True,
    )
    return_condition = fields.Selection(
        [("good", "Good"), ("damaged", "Damaged"), ("lost", "Lost")],
        string="Condition on Return",
        readonly=True,
        copy=False,
        tracking=True,
    )
    return_note = fields.Text(string="Return Notes", readonly=True, copy=False)
    rejection_reason = fields.Text(readonly=True, copy=False)
    maintenance_request_id = fields.Many2one("maintenance.request", string="Maintenance Request", readonly=True, copy=False)
    is_overdue = fields.Boolean(string="Overdue", compute="_compute_is_overdue", search="_search_is_overdue")
    duration_days = fields.Integer(string="Duration (Days)", compute="_compute_duration_days")
    color = fields.Integer()

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", _("New")) == _("New"):
                vals["name"] = self.env["ir.sequence"].next_by_code("asset.loan") or _("New")
        return super().create(vals_list)

    @api.depends("state", "date_due")
    def _compute_is_overdue(self):
        now = fields.Datetime.now()
        for loan in self:
            loan.is_overdue = loan.state == "on_loan" and bool(loan.date_due) and loan.date_due < now

    def _search_is_overdue(self, operator, value):
        if operator not in ("in", "not in"):
            return NotImplemented
        overdue = Domain("state", "=", "on_loan") & Domain("date_due", "<", fields.Datetime.now())
        wanted = (operator == "in") == (True in value)
        return overdue if wanted else ~overdue

    @api.depends("date_start", "date_due")
    def _compute_duration_days(self):
        for loan in self:
            if loan.date_start and loan.date_due:
                loan.duration_days = max((loan.date_due - loan.date_start).days, 0) + 1
            else:
                loan.duration_days = 0

    @api.constrains("date_start", "date_due")
    def _check_dates(self):
        for loan in self:
            if loan.date_due <= loan.date_start:
                raise ValidationError(_("The return date must be later than the borrow date."))

    @api.constrains("equipment_id")
    def _check_loanable(self):
        for loan in self:
            if not loan.equipment_id.is_loanable:
                raise ValidationError(_("%(asset)s is not available for loans.", asset=loan.equipment_id.display_name))

    @api.constrains("equipment_id", "date_start", "date_due", "state")
    def _check_double_booking(self):
        for loan in self.filtered(lambda loan: loan.state in ACTIVE_STATES):
            clash = self.sudo().search(
                [
                    ("id", "!=", loan.id),
                    ("equipment_id", "=", loan.equipment_id.id),
                    ("state", "in", ACTIVE_STATES),
                    ("date_start", "<", loan.date_due),
                    ("date_due", ">", loan.date_start),
                ],
                limit=1,
            )
            if clash:
                raise ValidationError(
                    _(
                        "%(asset)s is already booked by %(loan)s for an overlapping period.",
                        asset=loan.equipment_id.display_name,
                        loan=clash.name,
                    )
                )

    def _ensure_state(self, *states):
        for loan in self:
            if loan.state not in states:
                raise UserError(
                    _(
                        "%(loan)s cannot do this while it is %(state)s.",
                        loan=loan.name,
                        state=dict(self._fields["state"].selection)[loan.state],
                    )
                )

    def _ensure_manager(self):
        if not self.env.user.has_group(MANAGER_GROUP):
            raise AccessError(_("Only loan managers can approve, reject, hand over or register returns."))

    def _loan_managers(self):
        return self.env.ref(MANAGER_GROUP).sudo().all_user_ids.filtered(lambda user: not user.share)

    def action_submit(self):
        self._ensure_state("draft")
        self.write({"state": "requested"})
        managers = self._loan_managers()
        for loan in self:
            for manager in managers:
                loan.activity_schedule(
                    APPROVAL_ACTIVITY,
                    user_id=manager.id,
                    summary=_("Approve the loan of %(asset)s", asset=loan.equipment_id.display_name),
                )
        return True

    def action_approve(self):
        self._ensure_manager()
        self._ensure_state("requested")
        self.write({"state": "approved", "approver_id": self.env.uid})
        self.activity_unlink([APPROVAL_ACTIVITY])
        return True

    def action_reject(self):
        self._ensure_manager()
        self._ensure_state("requested", "approved")
        return {
            "type": "ir.actions.act_window",
            "name": _("Reject Loan"),
            "res_model": "asset.loan.reject.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_loan_ids": self.ids},
        }

    def _reject(self, reason):
        self._ensure_manager()
        self._ensure_state("requested", "approved")
        self.write({"state": "rejected", "rejection_reason": reason})
        self.activity_unlink([APPROVAL_ACTIVITY])
        for loan in self:
            loan.message_post(body=_("Loan rejected: %(reason)s", reason=reason), partner_ids=loan.borrower_id.partner_id.ids)

    def action_hand_over(self):
        self._ensure_manager()
        self._ensure_state("approved")
        self.write({"state": "on_loan", "date_handed_over": fields.Datetime.now()})
        return True

    def action_return(self):
        self._ensure_manager()
        self._ensure_state("on_loan")
        return {
            "type": "ir.actions.act_window",
            "name": _("Register Return"),
            "res_model": "asset.loan.return.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_loan_id": self.id},
        }

    def _register_return(self, condition, note, date_returned):
        self._ensure_manager()
        self._ensure_state("on_loan")
        for loan in self:
            vals = {
                "state": "returned",
                "return_condition": condition,
                "return_note": note,
                "date_returned": date_returned,
            }
            if condition in ("damaged", "lost"):
                vals["maintenance_request_id"] = loan._create_maintenance_request(condition, note).id
            loan.write(vals)
        self.activity_unlink([OVERDUE_ACTIVITY])

    def _create_maintenance_request(self, condition, note):
        self.ensure_one()
        label = dict(self._fields["return_condition"].selection)[condition]
        return self.env["maintenance.request"].sudo().create(
            {
                "name": _("%(asset)s returned %(condition)s (%(loan)s)", asset=self.equipment_id.name, condition=label.lower(), loan=self.name),
                "equipment_id": self.equipment_id.id,
                "maintenance_type": "corrective",
                "description": note,
                "company_id": self.company_id.id,
            }
        )

    def action_open_maintenance_request(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "res_model": "maintenance.request",
            "res_id": self.maintenance_request_id.id,
            "view_mode": "form",
        }

    def action_cancel(self):
        self._ensure_state("draft", "requested", "approved")
        for loan in self:
            if loan.borrower_id != self.env.user and not self.env.user.has_group(MANAGER_GROUP):
                raise AccessError(_("Only the borrower or a loan manager can cancel %(loan)s.", loan=loan.name))
        self.write({"state": "cancelled"})
        self.activity_unlink([APPROVAL_ACTIVITY])
        return True

    def action_reset_to_draft(self):
        self._ensure_state("rejected", "cancelled")
        self.write({"state": "draft", "approver_id": False, "rejection_reason": False})
        return True

    def unlink(self):
        if any(loan.state not in ("draft", "cancelled") for loan in self):
            raise UserError(_("Only draft or cancelled loans can be deleted."))
        return super().unlink()

    @api.model
    def _cron_remind_overdue_loans(self):
        overdue = self.search([("is_overdue", "=", True)])
        today = fields.Date.context_today(self)
        for loan in overdue:
            if loan.activity_ids.filtered(lambda activity: activity.activity_type_id == self.env.ref(OVERDUE_ACTIVITY)):
                continue
            loan.activity_schedule(
                OVERDUE_ACTIVITY,
                date_deadline=today,
                user_id=loan.borrower_id.id,
                summary=_("Return %(asset)s, it was due on %(due)s", asset=loan.equipment_id.display_name, due=fields.Date.to_string(loan.date_due)),
            )
        return overdue
