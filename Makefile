PYTHON ?= python3
COREPACK_HOME ?= $(CURDIR)/.cache/corepack
PNPM ?= COREPACK_HOME=$(COREPACK_HOME) corepack pnpm
PY_SRC := $(CURDIR)/apps/api/src:$(CURDIR)/packages/adapters/src:$(CURDIR)/packages/cli/src:$(CURDIR)/packages/domain/src:$(CURDIR)/packages/llm/src:$(CURDIR)/packages/reports/src:$(CURDIR)/packages/rules/src

DB ?= data/a_share_risk.db
CHECK_DB ?= /tmp/a_share_risk_check.db
CHECK_WORKBENCH ?= /tmp/a_share_risk_workbench_check.html
CHECK_MANIFEST ?= /tmp/a_share_risk_bootstrap_manifest_check.json

check:
	$(PYTHON) scripts/doctor.py --json --skip-socket
	$(PYTHON) -m unittest discover -s tests
	$(PYTHON) scripts/run_harness.py
	$(PYTHON) scripts/scan_fixtures.py
	$(PYTHON) scripts/run_backtest_fixture.py
	$(PYTHON) scripts/parse_fupanwang_snapshot.py harness/fupanwang_snapshots --compact
	$(PYTHON) scripts/fetch_fupanwang.py --help
	$(PYTHON) scripts/ingest_tencent_universe.py --help
	$(PYTHON) scripts/run_backtest_batch_db.py --help
	PYTHONPATH=$(PY_SRC) $(PYTHON) -m a_share_risk_cli.main --dry-run
	$(PYTHON) scripts/bootstrap_local.py --db $(CHECK_DB) --output $(CHECK_WORKBENCH) --manifest $(CHECK_MANIFEST)

test:
	$(PYTHON) -m unittest discover -s tests

doctor:
	$(PYTHON) scripts/doctor.py --skip-socket

doctor-dev:
	$(PYTHON) scripts/doctor.py --strict --require-dev-deps

harness:
	$(PYTHON) scripts/run_harness.py

ingest-fixtures:
	$(PYTHON) scripts/ingest_fixtures.py

ingest-contracts:
	$(PYTHON) scripts/ingest_contracts.py

parse-fupanwang:
	$(PYTHON) scripts/parse_fupanwang_snapshot.py harness/fupanwang_snapshots

fetch-fupanwang:
	$(PYTHON) scripts/fetch_fupanwang.py $(TARGET) --db $(DB)

ingest-tencent-universe:
	$(PYTHON) scripts/ingest_tencent_universe.py $(UNIVERSE) --db $(DB)

ingest-backtest-fixture:
	$(PYTHON) scripts/ingest_backtest_fixture.py

scan:
	$(PYTHON) scripts/scan_fixtures.py

scan-db:
	$(PYTHON) scripts/scan_db.py $(DATE)

backtest:
	$(PYTHON) scripts/run_backtest_fixture.py

backtest-db:
	$(PYTHON) scripts/run_backtest_db.py $(DATE)

backtest-batch-db:
	$(PYTHON) scripts/run_backtest_batch_db.py --db $(DB) --start-date $(START_DATE) --end-date $(END_DATE)

workbench:
	$(PYTHON) scripts/render_workbench.py $(SYMBOL) $(DATE)

workbench-smoke:
	$(PYTHON) scripts/bootstrap_local.py --db $(CHECK_DB) --output $(CHECK_WORKBENCH) --manifest $(CHECK_MANIFEST)

serve-api:
	$(PYTHON) scripts/serve_api.py --db $(DB) --host 127.0.0.1 --port 8000

start:
	PYTHONPATH=$(PY_SRC) $(PYTHON) -m a_share_risk_cli.main start --db $(DB)

web-install:
	$(PNPM) install --ignore-scripts --registry=https://registry.npmjs.org

web-build:
	$(PNPM) --filter web build

web-dev:
	A_SHARE_API_BASE_URL=http://127.0.0.1:8000 $(PNPM) --filter web dev

bootstrap-local:
	$(PYTHON) scripts/bootstrap_local.py --db $(DB) --output data/workbench.html --manifest data/bootstrap_manifest.json

analyze-db:
	$(PYTHON) scripts/analyze_db.py $(SYMBOL) $(DATE)

analyze:
	$(PYTHON) scripts/analyze_fixture.py $(FIXTURE)
