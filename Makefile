SHELL := /usr/bin/env bash
.DEFAULT_GOAL := help

.PHONY: help setup doctor test probe dry-run smoke subset core full all release regress sharded render audit report view net-view prune runlist audit-watch stability local-audit site contamination

help: ## show this help
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  make %-10s %s\n", $$1, $$2}'

setup: ## install Harbor (pinned) + check docker
	./scripts/bench.sh setup

doctor: ## check docker/harbor/adapter/credentials (ARGS=--probe for live probes)
	./scripts/bench.sh doctor $(ARGS)

test: ## harness unit tests: moca run line + session mirror, report parsers, site builder, harbor pin guard (no spend)
	PYTHONPATH="$(CURDIR)" "$$(uv tool dir)/harbor/bin/python" test/moca_run_command_test.py
	PYTHONPATH="$(CURDIR)" "$$(uv tool dir)/harbor/bin/python" test/moca_agent_config_test.py
	PYTHONPATH="$(CURDIR)" "$$(uv tool dir)/harbor/bin/python" test/hermes_adapter_test.py
	PYTHONPATH="$(CURDIR)" "$$(uv tool dir)/harbor/bin/python" test/hermes_timeout_mirror_test.py
	PYTHONPATH="$(CURDIR)" "$$(uv tool dir)/harbor/bin/python" test/pi_adapter_test.py
	PYTHONPATH="$(CURDIR)" "$$(uv tool dir)/harbor/bin/python" test/opencode_web_policy_test.py
	PYTHONPATH="$(CURDIR)" "$$(uv tool dir)/harbor/bin/python" test/opencode_accounting_test.py
	python3 test/model_capabilities_test.py
	python3 test/bench_moca_knobs_test.py
	python3 test/bench_instruments_test.py
	python3 test/compare_arms_test.py
	python3 test/topup_cells_test.py
	python3 test/screen_cells_test.py
	python3 test/regress_test.py
	python3 test/bench_cell_stability_test.py
	python3 test/bench_local_tasks_test.py
	python3 test/bench_report_steps_test.py
	python3 test/bench_report_compare_test.py
	python3 test/bench_report_report_test.py
	python3 test/bench_report_audit_test.py
	python3 test/bench_runlist_guard_test.py
	python3 test/bench_shards_test.py
	python3 test/bench_pin_guard_test.py
	python3 test/audit_contamination_test.py
	python3 test/build_site_test.py

probe: ## live credential probes (one tiny request per agent)
	./scripts/bench.sh probe

dry-run: ## validate the rendered job config (ARGS=smoke|subset|core|full|all|audit, default subset)
	./scripts/bench.sh dry-run $(or $(ARGS),subset)

smoke: ## run the hello-world task across all agents (pipeline + auth check)
	./scripts/bench.sh run smoke

subset: ## run the legacy Terminal-Bench 2.0 subset (N_TASKS=20 default)
	./scripts/bench.sh run subset

core: ## run the core-v2 instrument (14 cells × 3 attempts: moca release gate)
	./scripts/bench.sh run core

full: ## run the full-v2 comparison instrument (41 rendered → 39 scoreable cells × 3 attempts)
	./scripts/bench.sh run full

release: ## run the core-v2 release-gate job (the authored arm was dropped 2026-12-26)
	./scripts/bench.sh run core

all: ## run all 89 Terminal-Bench 2.0 tasks (expensive: images, hours)
	./scripts/bench.sh run all

regress: ## gate a core-v2 moca release vs the baseline (ARGS="<core-job[+core-job…]>")
	python3 scripts/regress.py $(ARGS)

sharded: ## run a profile as N sequential shards (PROFILE=subset SHARDS=4; prunes images between)
	./scripts/sharded_run.sh $(or $(PROFILE),subset) $(or $(SHARDS),4)

render: ## render the effective config to results/ and print its path
	./scripts/bench.sh render $(or $(ARGS),subset)

audit: ## oracle/nop task-quality audit over docs/tb2-all.txt (no tokens; drops batch images)
	./scripts/audit.sh $(or $(TASKS),docs/tb2-all.txt)

runlist: ## derive docs/tb2-measurable.txt + docs/tb2-watch.txt from the audit (no spend)
	./scripts/runlist.sh

local-audit: ## oracle/nop audit of tasks/repairs + tasks/authored (zero model tokens)
	./scripts/audit-local.sh

stability: ## derive docs/cell-stability.json + docs/tb2-ranking.txt from the job store (no spend)
	python3 scripts/cell_stability.py --print

audit-watch: ## re-audit the cells that are not healthy (no tokens) — did any get fixed, or rot?
	./scripts/audit-watch.sh

arms: ## paired single-agent arm comparison + SVG charts (ARGS="label=job …", OUT=docs/x.md)
	python3 scripts/compare_arms.py $(ARGS) $(if $(OUT),--out=$(OUT),)

report: ## tables from results/jobs: ARGS="runs|summary <job>|matrix <job>…|compare <job>…"; JOBS="<job>…" regenerates docs/bench-latest.md
	@if [ -n "$(JOBS)" ]; then \
	  python3 scripts/bench_report.py export $(JOBS) && \
	  python3 scripts/bench_report.py report $(JOBS) --out=docs/bench-latest.md && \
	  echo "report: docs/bench-latest.md"; \
	else python3 scripts/bench_report.py $(or $(ARGS),runs); fi

site: ## rebuild the static comparison site in site/ from results/jobs (no spend)
	python3 scripts/build_site.py

contamination: ## audit results/jobs/ agent transcripts for benchmark-solution lookups (no spend)
	python3 scripts/audit_contamination.py $(ARGS)

view: ## browse job results in the web viewer (bound to 127.0.0.1)
	./scripts/bench.sh view

net-view: ## browse job results bound to 0.0.0.0 (LAN access; the viewer has no auth)
	./scripts/bench.sh view --host 0.0.0.0

prune: ## reclaim docker disk (image + system prune)
	./scripts/bench.sh prune
