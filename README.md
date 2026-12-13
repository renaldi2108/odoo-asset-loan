# Asset Loans for Odoo

An Odoo 20 module for managing **company asset loans to employees**. Employees request to borrow a laptop, projector,
camera, or other device for a given period; a *loan manager* approves or rejects the request, hands over the asset,
and then registers its return along with its condition.

The module is built on top of Odoo's standard **Maintenance** app, so every loanable asset is a regular *equipment*
that now has a loan status, a current borrower, and a loan history.

![Loans by status](docs/screenshots/loans-kanban.png)

## Table of Contents

- [Features](#features)
- [Installation and Running](#installation-and-running)
- [Make Commands](#make-commands)
- [Key Concepts](#key-concepts)
- [How It Works](#how-it-works)
  - [Status flow (workflow)](#status-flow-workflow)
  - [Step details](#step-details)
  - [Validation rules](#validation-rules)
  - [Asset status on equipment](#asset-status-on-equipment)
  - [Automatic overdue reminders](#automatic-overdue-reminders)
  - [Integration with Maintenance](#integration-with-maintenance)
  - [Access rights](#access-rights)
- [User Guide](#user-guide)
  - [1. Setting up loanable assets](#1-setting-up-loanable-assets)
  - [2. Configuring users and groups](#2-configuring-users-and-groups)
  - [3. Employee: requesting a loan](#3-employee-requesting-a-loan)
  - [4. Loan manager: approving or rejecting](#4-loan-manager-approving-or-rejecting)
  - [5. Loan manager: handing over the asset](#5-loan-manager-handing-over-the-asset)
  - [6. Loan manager: registering the return](#6-loan-manager-registering-the-return)
  - [7. Cancelling and resubmitting](#7-cancelling-and-resubmitting)
  - [8. Monitoring and reporting](#8-monitoring-and-reporting)
- [Menu Structure](#menu-structure)
- [Demo Data](#demo-data)
- [Module Structure](#module-structure)
- [Technical Reference](#technical-reference)
- [Testing](#testing)
- [Troubleshooting](#troubleshooting)
- [Screenshots](#screenshots)
- [License](#license)

## Features

- **Loan requests.** Employees choose an asset, a loan period, and a purpose, then submit the request.
- **Approval.** Every loan manager automatically gets an *activity* to approve. Managers can approve, or reject with a
  reason that is sent to the borrower.
- **Hand-over and return.** Managers record the hand-over time, print a *hand-over receipt*, and register the return
  along with the asset's condition.
- **Damage and loss.** Assets returned damaged or lost automatically open a corrective *maintenance request*.
- **No double booking.** An asset cannot be requested, approved, or loaned twice for overlapping periods.
- **Overdue reminders.** A daily scheduled action flags overdue loans and gives the borrower a reminder *activity*,
  once per loan.
- **Asset status.** Equipment shows whether the asset is available, reserved, or on loan, who the borrower is, and a
  *smart button* to its loan history.
- **Multiple views.** Kanban by status, list, calendar, pivot, and graph, with *My Loans*, *To Approve*,
  *To Hand Over*, *On Loan*, and *Overdue* filters.
- **Access rights.** Borrowers only see and manage their own loans; loan managers see everything.
- **Multi-company.** Loans belong to a company and are only visible to users in that company.

## Installation and Running

### Prerequisites

- macOS or Linux
- Python 3.12 (Odoo 20 supports 3.12 through 3.14)
- PostgreSQL 16 or newer, running locally, with a *role* for your user that is allowed to create databases
- Git and make

Docker is not required: Odoo runs directly from source inside a Python virtual environment.

On macOS with Homebrew:

```bash
brew install python@3.12 postgresql@18
brew services start postgresql@18
```

On Linux (Debian/Ubuntu), make sure a PostgreSQL role exists for your user:

```bash
sudo -u postgres createuser --createdb $USER
```

### Installation

```bash
git clone <repository-url> odoo-asset-loan
cd odoo-asset-loan
make setup
```

`make setup` does three things:

1. Downloads the Odoo 20 source (branch `20.0`) into the `odoo/` folder.
2. Creates a virtual environment in `.venv/` and installs Odoo's dependencies, plus `watchdog` so the server
   restarts automatically when Python code changes.
3. Copies `odoo.conf.example` to `odoo.conf`.

The `odoo/` and `.venv/` folders and the `odoo.conf` file are not under version control.

### Configuration

Default contents of `odoo.conf`:

```ini
[options]
addons_path = odoo/addons,addons
db_name = asset_loan
dbfilter = ^asset_loan$
http_port = 8069
admin_passwd = change-me
log_level = info
```

Change `admin_passwd` (the master password for database management) before using it outside a local environment. If
you use a different database name, update `db_name` and `dbfilter` as well.

### Running

```bash
make init   # create the "asset_loan" database and install the module with demo data
make run    # run Odoo at http://localhost:8069
```

Log in with `admin` / `admin`, then open the **Asset Loans** app. To try it as a regular employee, log in with the
demo user `demo` / `demo` (Marc Demo).

### PDF Reports

The hand-over receipt can be opened as an HTML preview without any extra software. To download it as a PDF, Odoo
needs a PDF engine: install **wkhtmltopdf**, or Odoo's Paper Muncher via the `base_report_paper_muncher` module.

## Make Commands

| Command | Description |
|---|---|
| `make setup` | Downloads Odoo 20 and installs the Python dependencies. |
| `make init` | Creates the `asset_loan` database and installs the module with demo data. |
| `make run` | Runs Odoo in development mode (views and Python code reload automatically on change). |
| `make update` | Updates the module in the database after changes to data, views, or fields. |
| `make test` | Creates a fresh `asset_loan_test` database, installs the module, and runs its tests. |
| `make shell` | Opens an Odoo shell (interactive Python) on the `asset_loan` database. |

The database names can be overridden with the `DB=…` and `TEST_DB=…` variables, e.g. `make run DB=my_database`. The
Python version can be overridden with `PYTHON=…`, e.g. `make setup PYTHON=python3.13`.

> **When do I need `make update`?** `make run` already reloads XML views and Python code automatically. However, if
> you add a new field, change XML data (sequence, cron, activity type, security), or change `__manifest__.py`, stop
> the server and run `make update` before running `make run` again.

## Key Concepts

| Term | Meaning |
|---|---|
| **Asset / Equipment** | A company-owned item, managed in the Maintenance app (`maintenance.equipment`). |
| **Available for Loans** | A checkbox on equipment indicating that the asset may be borrowed. |
| **Loan** | A single loan record (`asset.loan`) with a reference number such as `LOAN/2026/0001`. |
| **Borrower** | The employee borrowing the asset. Defaults to the user who created the loan. |
| **Loan Manager** | A user authorized to approve, reject, hand over, and register returns. |
| **Borrow From / Return By** | The loan start date-time and the return deadline. |
| **Overdue** | An *On Loan* loan that is past its *Return By* date. |

## How It Works

### Status flow (workflow)

```
 Draft ──Submit──► Requested ──Approve──► Approved ──Hand Over──► On Loan ──Register Return──► Returned
                       │                      │
                       └────────Reject────────┴──► Rejected ──Reset to Draft──► Draft

 Draft, Requested, Approved ──Cancel──► Cancelled ──Reset to Draft──► Draft
```

| Status | Meaning | Blocks the asset? |
|---|---|---|
| **Draft** | Newly created loan, not yet submitted. Can still be edited and deleted. | No |
| **Requested** | Submitted, awaiting the loan manager's decision. | Yes (reserved) |
| **Approved** | Approved, the asset is waiting to be handed over. | Yes (reserved) |
| **On Loan** | The asset has been handed over and is with the borrower. | Yes (on loan) |
| **Returned** | The asset is back; the return condition is recorded. | No |
| **Rejected** | Rejected by the loan manager with a reason. | No |
| **Cancelled** | Cancelled by the borrower or manager before hand-over. | No |

Every change to the status, asset, borrower, dates, approver, and return condition is automatically logged in the
**chatter** (the history on the right/bottom of the form), providing a complete audit trail.

### Step details

| Step | Button | Who | From status | What happens |
|---|---|---|---|---|
| Submit | **Submit** | Borrower | Draft | Checked against other bookings for the same asset; status becomes *Requested*; every loan manager gets a **Loan Approval** activity ("Approve the loan of …"). |
| Approve | **Approve** | Loan manager | Requested | The manager is recorded as *Approved By*; status becomes *Approved*; all Loan Approval activities are removed. |
| Reject | **Reject** | Loan manager | Requested, Approved | Opens a wizard where a reason is **required**; the reason is stored in *Rejection Reason* and sent to the borrower as a chatter message; approval activities are removed. |
| Hand over | **Hand Over** | Loan manager | Approved | The hand-over time (*Handed Over On*) is recorded; status becomes *On Loan*; the equipment shows an "On Loan" ribbon. |
| Register return | **Register Return** | Loan manager | On Loan | Opens a wizard: return date, condition (*Good*, *Damaged*, *Lost*), and notes. *Damaged*/*Lost* conditions require notes and create a maintenance request. Overdue reminder activities are removed. |
| Cancel | **Cancel** | Owning borrower or loan manager | Draft, Requested, Approved | Status becomes *Cancelled*; approval activities are removed. Cannot be cancelled once the asset has been handed over. |
| Reset to draft | **Reset to Draft** | Borrower or loan manager | Rejected, Cancelled | Back to *Draft*; approver and rejection reason are cleared, so the request can be corrected and resubmitted. |

Buttons only appear in the appropriate statuses, and manager-only buttons are hidden from borrowers. In addition,
every action is also **validated on the server**: calling an action in the wrong status raises the error
"*LOAN/… cannot do this while it is …*", and manager-only actions called by non-managers (e.g. via the API or
XML-RPC) are refused with an *AccessError*.

### Validation rules

| Rule | Error message |
|---|---|
| *Return By* must be later than *Borrow From*. | *The return date must be later than the borrow date.* |
| Only equipment with **Available for Loans** checked can be borrowed. The asset choices on the form are filtered accordingly. | *… is not available for loans.* |
| *Requested*, *Approved*, and *On Loan* loans for the same asset must not have overlapping periods. *Draft* does not reserve the asset. | *… is already booked by LOAN/… for an overlapping period.* |
| Only *Draft* and *Cancelled* loans can be deleted. | *Only draft or cancelled loans can be deleted.* |

**How the double-booking check works.** Two periods conflict when `start_A < end_B` **and** `end_A > start_B`. This
means periods that only touch at the edges (e.g. one loan ends at 10:00 and another starts at 10:00) are not
considered conflicting. The check runs with full privileges (`sudo`), so conflicts with other people's loans are still
detected even though the borrower cannot see those records. Because *Draft* loans are not checked, several employees
may prepare drafts for the same asset and period; whoever *submits* first gets it.

**Duration.** *Duration (Days)* counts both ends: borrowing from May 1 to May 3 = 3 days.

### Asset status on equipment

The module adds the following fields to every equipment:

| Field | Description |
|---|---|
| **Available for Loans** | Check to make the asset borrowable. |
| **Loan Status** | *Not Loanable*, *Available*, *Reserved*, or *On Loan* (computed automatically). |
| **Borrowed By** | The borrower of the current or reserved loan. |
| **Loans** (smart button) | Number of loans for this asset; click to open the list. New loans created from there have the asset pre-filled. |

How *Loan Status* is determined:

1. If *Available for Loans* is not checked → **Not Loanable**.
2. If there is an *On Loan* loan → **On Loan** (and an "On Loan" ribbon appears on the form).
3. If there is a *Requested* or *Approved* loan → **Reserved**.
4. Otherwise → **Available**.

### Automatic overdue reminders

The scheduled action **"Asset Loans: remind borrowers of overdue returns"** runs daily (first at 01:00 the day after
the module is installed). Each run:

1. Finds all *On Loan* loans whose *Return By* has passed (`is_overdue = True`).
2. For each of those loans, creates an **Overdue Return** activity for the borrower with today's deadline
   ("Return … , it was due on …").
3. Loans that already have an Overdue Return activity are skipped, so borrowers **never receive duplicate
   reminders**.

The reminder activity is removed automatically when the manager registers the return. The *Overdue* status itself is
computed in real time: overdue rows show in red in the list view immediately and appear in the *Overdue* filter
without waiting for the cron.

To run the cron manually (e.g. while trying things out), enable **Developer Mode**, go to
**Settings → Technical → Automation → Scheduled Actions**, select the cron above, and click **Run Manually**.

### Integration with Maintenance

When an asset is returned in **Damaged** or **Lost** condition, the module automatically creates a *Corrective*
**maintenance request** for that asset:

- Title: `<asset name> returned damaged (LOAN/2026/0001)` or `… returned lost …`
- Description: the return notes entered by the manager
- Company: the same as the loan's company

The request appears in the Maintenance app for the maintenance team to follow up, and can be opened directly from the
**Maintenance Request** smart button on the loan form.

### Access rights

| Group | Access |
|---|---|
| **Asset Loans / Borrower** | Automatically granted to **all internal users**. Can create, submit, and cancel loans, and only sees their own loans. |
| **Asset Loans / Loan Manager** | Sees all loans; approves, rejects, hands over, and registers returns. Has access to the *All Loans*, *To Approve*, *Overdue*, and *Reporting* menus. The `admin` user is automatically in this group. |

Security layers applied:

- Borrower **record rule**: only records where `borrower_id = current user`.
- Multi-company **record rule**: only records from the user's currently active companies.
- The reject and return **wizards** are only accessible to loan managers.
- **Server-side group checks** on approve, reject, hand over, and register return.
- **Cancel** can only be performed by the loan's own borrower or a loan manager.

## User Guide

### 1. Setting up loanable assets

1. Go to **Asset Loans → Assets** (or **Maintenance → Equipments**).
2. Click **New** to add an asset, or open an existing one.
3. Fill in the name, category, and serial number (the serial number appears on the receipt).
4. Check **Available for Loans**, then save.

The **Asset Loans → Assets** menu is already filtered to loanable assets, and new assets created from there have
*Available for Loans* checked automatically. To withdraw an asset from lending (e.g. while it is being repaired),
simply uncheck it; new loans for that asset will be refused.

### 2. Configuring users and groups

All employees with an internal user account are automatically **Borrowers**. To make someone a **Loan Manager**:

1. Go to **Settings → Users & Companies → Users** and select the user.
2. In the access rights section, find **Asset Loans** (category *Supply Chain*) and choose **Loan Manager**.
3. Save.

All loan managers receive an approval activity whenever a new request is submitted.

### 3. Employee: requesting a loan

1. Go to **Asset Loans → Loans → My Loans** and click **New**.
2. Fill in the form:
   - **Asset**: choose an asset (only loanable assets are shown).
   - **Borrower**: filled in automatically with your name.
   - **Borrow From / Return By**: defaults to now through 3 days from now; adjust as needed.
   - **Purpose**: the purpose of the loan (required).
3. Click **Submit**. If the asset is already reserved by someone else for the same period, an error message shows the
   conflicting loan number; change the dates or choose another asset.
4. Once submitted, the status becomes *Requested*. Follow progress and messages from the manager in the chatter.

> Loans still in *Draft* do not reserve the asset. Make sure to click **Submit** so the asset is locked for you.

### 4. Loan manager: approving or rejecting

1. Go to **Asset Loans → Loans → To Approve**, or click the **Loan Approval** activity under the clock (activity)
   icon in the navbar.
2. Open the loan and review the asset, period, and purpose.
3. Click **Approve** to approve, or **Reject**, enter a rejection reason, and click **Reject** in the wizard. The
   reason is sent to the borrower through the chatter.

Managers can also reject an *Approved* loan as long as the asset has not been handed over.

### 5. Loan manager: handing over the asset

1. Go to **Asset Loans → Loans → All Loans** and use the **To Hand Over** filter.
2. When the borrower picks up the asset, open the loan and click **Hand Over**. The hand-over time is recorded
   automatically.
3. Print the receipt via the **Print → Hand-over Receipt** icon. The receipt contains the asset, serial number,
   category, borrower, period, hand-over time, purpose, and "Handed over by" (approver) and "Received by" (borrower)
   signature fields.

### 6. Loan manager: registering the return

1. When the asset is returned, open the loan (**On Loan** or **Overdue** filter) and click **Register Return**.
2. In the wizard, fill in:
   - **Returned On**: defaults to now, can be adjusted.
   - **Condition**: *Good*, *Damaged*, or *Lost*.
   - **Notes**: condition notes; required for *Damaged* or *Lost*.
3. Click **Register Return**. The status becomes *Returned* and the asset is *Available* again.
4. For *Damaged*/*Lost* conditions, a warning shows that a corrective maintenance request was created. That request
   can be opened from the **Maintenance Request** smart button on the loan form.

### 7. Cancelling and resubmitting

- The borrower or manager can click **Cancel** while the status is still *Draft*, *Requested*, or *Approved*.
- *Rejected* or *Cancelled* loans can be returned to *Draft* with **Reset to Draft**, corrected, and resubmitted.
- Loans that are no longer needed can be deleted while they are *Draft* or *Cancelled*.

### 8. Monitoring and reporting

- **Kanban** (*All Loans*): a board by status, including empty status columns.
- **Calendar**: view the asset usage schedule; filter by asset in the side panel to check availability.
- **Overdue**: a list of loans that are late to be returned, for follow-up.
- **Reporting → Loans Analysis**: pivot and graph, e.g. number of loans per category, per asset, or per borrower. Use
  *Group By* Status, Asset, Category, or Borrower.
- **Equipment**: see *Loan Status* and *Borrowed By* in the equipment list to know where each asset is.

## Menu Structure

```
Asset Loans
├── Loans
│   ├── My Loans          all users       own loans
│   ├── All Loans         loan manager    all loans (kanban, list, form, calendar, pivot, graph)
│   ├── To Approve        loan manager    requests in Requested status
│   └── Overdue           loan manager    overdue loans
├── Assets                all users       loanable equipment
└── Reporting             loan manager    Loans Analysis (pivot, graph)
```

Filters available in search: *My Loans*, *To Approve*, *To Hand Over*, *On Loan*, *Overdue*, *Borrow Date*,
*My Activities*, plus Group By *Status*, *Asset*, *Category*, and *Borrower*.

## Demo Data

`make init` installs demo data (with `--with-demo`): six equipment items from the Maintenance demo data are marked
*Available for Loans*, plus loans in every status, with dates relative to the installation day:

| Loan | Borrower | Status | Notes |
|---|---|---|---|
| Client workshop in Bandung | Marc Demo | On Loan | 2 days overdue, for trying the overdue feature |
| Working from the Surabaya branch | Administrator | On Loan | Still within the period |
| Product demo for the sales team | Marc Demo | Requested | Awaiting approval |
| Second screen for the annual report | Marc Demo | Approved | Awaiting hand-over |
| Training for new hires | Marc Demo | Returned | Good condition |
| Printing invitations at home | Marc Demo | Rejected | Reason: the printer may not be taken home |
| Recording the quarterly town hall | Marc Demo | Draft | Not yet submitted |

Log in as `demo` / `demo` to experience the borrower side, and `admin` / `admin` for the loan manager side.

## Module Structure

```
addons/asset_loan/
├── __manifest__.py                       Module metadata, dependency (maintenance), data file list
├── models/
│   ├── asset_loan.py                     Loan model: fields, workflow, validation, overdue cron
│   └── maintenance_equipment.py          Loan fields on equipment: status, borrower, smart button
├── wizard/
│   ├── asset_loan_reject_wizard.py       Rejection wizard (reason required)
│   └── asset_loan_return_wizard.py       Return wizard (date, condition, notes)
├── security/
│   ├── asset_loan_groups.xml             Borrower and Loan Manager groups
│   └── ir.access.csv                     Model access rights and record rules
├── data/
│   ├── ir_sequence_data.xml              LOAN/<year>/0001 numbering
│   ├── mail_activity_type_data.xml       Loan Approval and Overdue Return activity types
│   └── ir_cron_data.xml                  Daily reminder scheduled action
├── views/
│   ├── asset_loan_views.xml              Search, list, form, kanban, calendar, pivot, graph, actions
│   ├── maintenance_equipment_views.xml   Equipment view extensions
│   └── asset_loan_menus.xml              App menus
├── report/asset_loan_report.xml          Hand-over receipt (QWeb)
├── demo/asset_loan_demo.xml              Demo data
├── static/description/icon.png           App icon
└── tests/test_asset_loan.py              Unit tests
```

## Technical Reference

### Model `asset.loan`

Inherits `mail.thread` and `mail.activity.mixin` (chatter, followers, activities, tracking).

| Field | Type | Description |
|---|---|---|
| `name` | Char | Reference, filled from the `asset.loan` sequence (`LOAN/%(year)s/` + 4 digits). |
| `equipment_id` | Many2one `maintenance.equipment` | The asset; restricted to `is_loanable = True`. |
| `category_id`, `serial_no` | Related | The asset's category (stored) and serial number. |
| `borrower_id` | Many2one `res.users` | The borrower; defaults to the current user. |
| `approver_id` | Many2one `res.users` | The approving manager. |
| `company_id` | Many2one `res.company` | The company; defaults to the active company. |
| `purpose` | Text | Purpose of the loan (required). |
| `date_start`, `date_due` | Datetime | Loan period; defaults to now through +3 days. |
| `date_handed_over`, `date_returned` | Datetime | Hand-over and return times. |
| `state` | Selection | `draft`, `requested`, `approved`, `on_loan`, `returned`, `rejected`, `cancelled`. |
| `return_condition`, `return_note` | Selection, Text | Return condition (`good`, `damaged`, `lost`) and notes. |
| `rejection_reason` | Text | Rejection reason. |
| `maintenance_request_id` | Many2one `maintenance.request` | Request created when damaged/lost. |
| `is_overdue` | Boolean (compute, searchable) | `state = on_loan` and `date_due < now`. |
| `duration_days` | Integer (compute) | Loan length in days, counting both ends. |

Public methods (callable from buttons or the API): `action_submit`, `action_approve`, `action_reject`,
`action_hand_over`, `action_return`, `action_cancel`, `action_reset_to_draft`, `action_open_maintenance_request`.
The internal methods `_reject(reason)` and `_register_return(condition, note, date_returned)` are called by the
wizards, and `_cron_remind_overdue_loans()` by the scheduled action.

### `maintenance.equipment` extension

`is_loanable`, `loan_ids`, `loan_count`, `current_loan_id`, `current_borrower_id`, `loan_status`, plus the
`action_view_loans()` method for the smart button.

### Example usage via the Odoo shell

```bash
make shell
```

```python
from odoo import fields

laptop = env["maintenance.equipment"].search([("is_loanable", "=", True)], limit=1)
loan = env["asset.loan"].create({
    "equipment_id": laptop.id,
    "purpose": "Client presentation",
    "date_start": "2026-12-15 08:00:00",
    "date_due": "2026-12-17 17:00:00",
})
loan.action_submit()
loan.action_approve()        # runs as admin (loan manager)
loan.action_hand_over()
loan._register_return("good", "Complete with charger", fields.Datetime.now())
env.cr.commit()              # the shell does not save changes without a commit
```

> Times are stored in the database in UTC; the web interface displays them in the user's time zone.

### Odoo customization techniques used

| Technique | Location |
|---|---|
| New model with chatter, activities, and tracking | `asset.loan` inherits `mail.thread` and `mail.activity.mixin` |
| Extending an existing model | `maintenance.equipment` gets new fields via `_inherit` |
| Extending existing views | Equipment form, list, and search views extended with `position` rules, without XPath |
| Workflow with buttons and a status bar | `state` field, header buttons, `statusbar` widget |
| Constraints | `@api.constrains` for dates, loanable assets, and double booking |
| Searchable computed fields | `is_overdue` (compute + `search`), equipment status |
| Wizards | Transient models for rejection and return |
| Security | Groups with *privileges*, and Odoo 20's `ir.access.csv` for both access rights and record rules |
| Sequence | Reference number `LOAN/2026/0001` |
| Scheduled action | Daily overdue reminder |
| QWeb report | Hand-over receipt |
| Cross-app integration | Damaged/lost returns create a `maintenance.request` |
| Odoo 20 view conventions | `<list>`, `<card>` view used by kanban, `<chatter/>`, Material Symbols icons |

## Testing

```bash
make test
```

Tests run in a fresh `asset_loan_test` database (the old one is dropped first) on port 8169, so they don't touch your
data and can run alongside `make run`. Test coverage:

- reference numbers come from the sequence;
- the full workflow from draft to returned, including the asset status at each step;
- access rights: borrowers cannot approve or hand over, and only see their own loans;
- steps must follow the workflow order;
- validation of dates, loanable assets, double booking, and drafts not blocking other bookings;
- rejection with a reason; cancellation by the borrower or manager;
- deletion only for draft and cancelled loans;
- a damaged return opens a maintenance request;
- the overdue reminder is created once and removed on return;
- duration calculation, the equipment smart button, and rendering the hand-over receipt.

## Troubleshooting

| Problem | Cause and solution |
|---|---|
| `make setup` fails: `python3.12: command not found` | Install Python 3.12, or use another version: `make setup PYTHON=python3.13`. |
| `make init` fails to connect to PostgreSQL | Make sure PostgreSQL is running (`brew services start postgresql@18`) and your user role exists and can create databases. |
| `database "asset_loan" already exists` | The database already exists. Use `make update`, or drop it first with `dropdb asset_loan` and then run `make init`. |
| Field or XML data changes don't show up | Stop the server, run `make update`, then `make run`. |
| The Asset Loans menu doesn't appear | Make sure the user is an internal user (not portal), and that the module is installed in the database you have open. |
| Approve/Hand Over buttons are not visible | The user is not a Loan Manager. Add the group via Settings → Users. |
| An asset doesn't appear when choosing an Asset | The equipment does not have *Available for Loans* checked, or belongs to another company. |
| The hand-over receipt can't be downloaded as PDF | Install wkhtmltopdf or the `base_report_paper_muncher` module; the HTML preview still works. |
| Overdue reminders don't appear | The cron runs once a day. Run it manually via Scheduled Actions (see [above](#automatic-overdue-reminders)). |

## Screenshots

| | |
|---|---|
| ![Loan list](docs/screenshots/loans-list.png) | ![Loan form](docs/screenshots/loan-form.png) |
| ![Calendar](docs/screenshots/loans-calendar.png) | ![Return wizard](docs/screenshots/return-wizard.png) |
| ![Equipment](docs/screenshots/equipment-form.png) | ![Hand-over receipt](docs/screenshots/hand-over-receipt.png) |

## License

This module is released under the LGPL-3 license, the same as Odoo Community.
