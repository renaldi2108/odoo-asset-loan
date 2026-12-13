from odoo import _, api, fields, models


class MaintenanceEquipment(models.Model):
    _inherit = "maintenance.equipment"

    is_loanable = fields.Boolean(string="Available for Loans", tracking=True)
    loan_ids = fields.One2many("asset.loan", "equipment_id", string="Loans")
    loan_count = fields.Integer(compute="_compute_loan_count")
    current_loan_id = fields.Many2one("asset.loan", string="Current Loan", compute="_compute_loan_status")
    current_borrower_id = fields.Many2one("res.users", string="Borrowed By", compute="_compute_loan_status")
    loan_status = fields.Selection(
        [("unavailable", "Not Loanable"), ("available", "Available"), ("reserved", "Reserved"), ("on_loan", "On Loan")],
        compute="_compute_loan_status",
    )

    @api.depends("loan_ids")
    def _compute_loan_count(self):
        counts = dict(
            self.env["asset.loan"]._read_group([("equipment_id", "in", self.ids)], ["equipment_id"], ["__count"])
        )
        for equipment in self:
            equipment.loan_count = counts.get(equipment, 0)

    @api.depends("is_loanable", "loan_ids.state", "loan_ids.borrower_id")
    def _compute_loan_status(self):
        for equipment in self:
            on_loan = equipment.loan_ids.filtered(lambda loan: loan.state == "on_loan")[:1]
            reserved = equipment.loan_ids.filtered(lambda loan: loan.state in ("requested", "approved"))[:1]
            current = on_loan or reserved
            equipment.current_loan_id = current
            equipment.current_borrower_id = current.borrower_id
            if not equipment.is_loanable:
                equipment.loan_status = "unavailable"
            elif on_loan:
                equipment.loan_status = "on_loan"
            elif reserved:
                equipment.loan_status = "reserved"
            else:
                equipment.loan_status = "available"

    def action_view_loans(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id("asset_loan.asset_loan_action")
        action["domain"] = [("equipment_id", "=", self.id)]
        action["context"] = {"default_equipment_id": self.id}
        action["name"] = _("Loans of %(asset)s", asset=self.display_name)
        return action
