ODOO_BRANCH ?= 20.0
PYTHON ?= python3.12
DB ?= asset_loan
TEST_DB ?= asset_loan_test
ODOO = .venv/bin/python odoo/odoo-bin -c odoo.conf

.PHONY: setup run init update test shell clean-test-db

setup: odoo .venv odoo.conf

odoo:
	git clone --depth 1 --branch $(ODOO_BRANCH) --single-branch https://github.com/odoo/odoo.git odoo

.venv: odoo
	$(PYTHON) -m venv .venv
	.venv/bin/pip install --upgrade pip wheel setuptools
	.venv/bin/pip install -r odoo/requirements.txt
	.venv/bin/pip install watchdog

odoo.conf:
	cp odoo.conf.example odoo.conf

init:
	$(ODOO) -d $(DB) -i asset_loan --with-demo --stop-after-init

update:
	$(ODOO) -d $(DB) -u asset_loan --stop-after-init

run:
	$(ODOO) -d $(DB) --dev=xml,reload

test: clean-test-db
	$(ODOO) -d $(TEST_DB) -i asset_loan --test-tags /asset_loan --stop-after-init --log-level=test --http-port=8169

shell:
	$(ODOO) shell -d $(DB)

clean-test-db:
	-dropdb --if-exists $(TEST_DB)
