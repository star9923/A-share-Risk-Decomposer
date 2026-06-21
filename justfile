set shell := ["zsh", "-lc"]

python := env_var_or_default("PYTHON", "python3")
corepack_home := env_var_or_default("COREPACK_HOME", justfile_directory() + "/.cache/corepack")
pnpm := "COREPACK_HOME=" + corepack_home + " corepack pnpm"
py_src := justfile_directory() + "/apps/api/src:" + justfile_directory() + "/packages/adapters/src:" + justfile_directory() + "/packages/cli/src:" + justfile_directory() + "/packages/domain/src:" + justfile_directory() + "/packages/llm/src:" + justfile_directory() + "/packages/reports/src:" + justfile_directory() + "/packages/rules/src"

init:
    {{python}} -m pip install --no-build-isolation '.[dev]'
    {{pnpm}} install --ignore-scripts --registry=https://registry.npmjs.org

check:
    {{python}} scripts/doctor.py --json --skip-socket
    {{python}} -m unittest discover -s tests
    {{python}} scripts/run_harness.py
    {{python}} scripts/scan_fixtures.py
    {{python}} scripts/run_backtest_fixture.py
    {{python}} scripts/parse_fupanwang_snapshot.py harness/fupanwang_snapshots --compact
    {{python}} scripts/fetch_fupanwang.py --help
    {{python}} scripts/ingest_tencent_universe.py --help
    {{python}} scripts/run_backtest_batch_db.py --help
    PYTHONPATH={{py_src}} {{python}} -m a_share_risk_cli.main --dry-run
    {{python}} scripts/bootstrap_local.py --db /tmp/a_share_risk_check.db --output /tmp/a_share_risk_workbench_check.html --manifest /tmp/a_share_risk_bootstrap_manifest_check.json

test:
    {{python}} -m unittest discover -s tests

doctor:
    {{python}} scripts/doctor.py --skip-socket

doctor-dev:
    {{python}} scripts/doctor.py --strict --require-dev-deps

harness:
    {{python}} scripts/run_harness.py

ingest-fixtures:
    {{python}} scripts/ingest_fixtures.py

ingest-contracts:
    {{python}} scripts/ingest_contracts.py

parse-fupanwang:
    {{python}} scripts/parse_fupanwang_snapshot.py harness/fupanwang_snapshots

fetch-fupanwang target db="data/a_share_risk.db":
    {{python}} scripts/fetch_fupanwang.py {{target}} --db {{db}}

ingest-tencent-universe universe db="data/a_share_risk.db":
    {{python}} scripts/ingest_tencent_universe.py {{universe}} --db {{db}}

ingest-backtest-fixture:
    {{python}} scripts/ingest_backtest_fixture.py

scan:
    {{python}} scripts/scan_fixtures.py

scan-db date:
    {{python}} scripts/scan_db.py {{date}}

backtest:
    {{python}} scripts/run_backtest_fixture.py

backtest-db date:
    {{python}} scripts/run_backtest_db.py {{date}}

backtest-batch-db start_date end_date db="data/a_share_risk.db":
    {{python}} scripts/run_backtest_batch_db.py --db {{db}} --start-date {{start_date}} --end-date {{end_date}}

workbench symbol date:
    {{python}} scripts/render_workbench.py {{symbol}} {{date}}

serve-api db="data/a_share_risk.db":
    {{python}} scripts/serve_api.py --db {{db}} --host 127.0.0.1 --port 8000

start db="data/a_share_risk.db":
    PYTHONPATH={{py_src}} {{python}} -m a_share_risk_cli.main start --db {{db}}

web-install:
    {{pnpm}} install --ignore-scripts --registry=https://registry.npmjs.org

web-build:
    {{pnpm}} --filter web build

web-dev:
    A_SHARE_API_BASE_URL=http://127.0.0.1:8000 {{pnpm}} --filter web dev

bootstrap-local db="data/a_share_risk.db":
    {{python}} scripts/bootstrap_local.py --db {{db}} --output data/workbench.html --manifest data/bootstrap_manifest.json

analyze-db symbol date:
    {{python}} scripts/analyze_db.py {{symbol}} {{date}}

analyze fixture:
    {{python}} scripts/analyze_fixture.py {{fixture}}
