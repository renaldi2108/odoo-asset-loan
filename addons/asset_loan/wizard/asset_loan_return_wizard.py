from odoo import fields, models


class AssetLoanReturnWizard(models.TransientModel):
    _name = "asset.loan.return.wizard"
    _description = "Register Asset Return"

    loan_id = fields.Many2one("asset.loan", string="Loan", required=True)
    equipment_id = fields.Many2one(related="loan_id.equipment_id")
    borrower_id = fields.Many2one(related="loan_id.borrower_id")
    date_returned = fields.Datetime(string="Returned On", required=True, default=fields.Datetime.now)
    condition = fields.Selection(
        [("good", "Good"), ("damaged", "Damaged"), ("lost", "Lost")],
        required=True,
        default="good",
    )
    note = fields.Text(string="Notes")

    def action_confirm(self):
        self.loan_id._register_return(self.condition, self.note, self.date_returned)
        return {"type": "ir.actions.act_window_close"}
