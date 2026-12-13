from odoo import fields, models


class AssetLoanRejectWizard(models.TransientModel):
    _name = "asset.loan.reject.wizard"
    _description = "Reject Asset Loans"

    loan_ids = fields.Many2many("asset.loan", string="Loans", required=True)
    reason = fields.Text(required=True)

    def action_confirm(self):
        self.loan_ids._reject(self.reason)
        return {"type": "ir.actions.act_window_close"}
