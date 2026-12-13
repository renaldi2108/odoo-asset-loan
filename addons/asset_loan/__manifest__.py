{
    "name": "Asset Loans",
    "version": "20.0.1.0.0",
    "summary": "Request, approve, hand over and return company assets",
    "description": """
Asset Loans
===========
Employees request to borrow company equipment (laptops, projectors, cameras, ...) for a period.
Loan managers approve or reject the request, hand the asset over and register its return.

* Approval workflow with activities for the loan managers
* No double booking: an asset cannot be lent twice in the same period
* Overdue loans are flagged every day and the borrower gets a reminder
* Returning a damaged or lost asset opens a corrective maintenance request
* Loan status, history and a smart button on every piece of equipment
* Hand-over receipt report
""",
    "category": "Supply Chain/Maintenance",
    "author": "Renaldi",
    "website": "https://github.com/renaldi2108",
    "license": "LGPL-3",
    "depends": ["maintenance"],
    "data": [
        "security/asset_loan_groups.xml",
        "security/ir.access.csv",
        "data/ir_sequence_data.xml",
        "data/mail_activity_type_data.xml",
        "data/ir_cron_data.xml",
        "wizard/asset_loan_reject_wizard_views.xml",
        "wizard/asset_loan_return_wizard_views.xml",
        "views/asset_loan_views.xml",
        "views/maintenance_equipment_views.xml",
        "views/asset_loan_menus.xml",
        "report/asset_loan_report.xml",
    ],
    "demo": ["demo/asset_loan_demo.xml"],
    "application": True,
    "installable": True,
}
