SHELL := /bin/sh

.PHONY: help env up down reset logs ps health seed test eval lint cost

help:
	@echo "make up      copy .env if missing, build and start the stack, then health check"
	@echo "make down    stop and remove containers (keeps volumes)"
	@echo "make reset   stop and remove containers AND volumes (wipes data)"
	@echo "make seed    rebuild the schema and reload the data pack"
	@echo "make logs    follow logs"
	@echo "make health  curl gateway and data-service health"
	@echo "make test    run unit tests"
	@echo "make eval    ask every eval question through the running stack and write EVALUATION.md"
	@echo "make lint    ruff (the same check as CI)"
	@echo "make cost    cost per question from the last eval run, written to COST.md"

env:
	@if [ ! -f .env ]; then cp .env.example .env; echo "created .env from .env.example"; else echo ".env already exists"; fi

up: env
	docker compose up -d --build --remove-orphans
	@sleep 5
	@$(MAKE) health

down:
	docker compose down

reset:
	docker compose down -v

seed:
	docker compose up -d postgres
	docker compose run --rm seed

logs:
	docker compose logs -f

ps:
	docker compose ps

health:
	@curl -fsS http://localhost:8080/health && echo
	@curl -fsS http://localhost:8080/clock && echo
	@curl -fsS http://localhost:8082/health && echo

test:
	python -m pytest tests/unit -q

eval:
	python eval/run_eval.py --synthesize

lint:
	ruff check .

cost:
	python scripts/cost_report.py
