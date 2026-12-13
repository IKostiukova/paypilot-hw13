# Обгортка для bash / macOS / Linux. Головна форма — docker compose (див. README).
#   make eval                       = docker compose run --rm eval
#   make eval SET=l12 DEFECTS=D26   змінні передаються в контейнер
#   make dry-run
#   make compare A=reports/run-…json B=reports/run-…json
export SET GATE CASE PROFILE DEFECTS JUDGE_MODEL

.PHONY: eval dry-run compare
eval:
	docker compose run --rm eval

dry-run:
	docker compose run --rm eval --dry-run

compare:
	docker compose run --rm eval --compare $(A) $(B)

# L14: агент у CI і вимір healer'а (потрібен ANTHROPIC_API_KEY у .env або в середовищі)
.PHONY: triage heal heal-report
triage:
	python3 evals/agent/triage.py triage
heal:
	python3 evals/agent/triage.py heal
heal-report:
	python3 scripts/heal_report.py --healer-dir evals/healer
