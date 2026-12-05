SHELL := /bin/sh

.PHONY: help env up down reset logs ps health test

help:
	@echo "make up      copy .env if missing, build and start the stack, then health check"
	@echo "make down    stop and remove containers (keeps volumes)"
	@echo "make reset   stop and remove containers AND volumes (wipes data)"
	@echo "make logs    follow logs"
	@echo "make health  curl gateway /health and /clock"
	@echo "make test    run unit tests"

env:
	@if [ ! -f .env ]; then cp .env.example .env; echo "created .env from .env.example"; else echo ".env already exists"; fi

up: env
	docker compose up -d --build
	@sleep 5
	@$(MAKE) health

down:
	docker compose down

reset:
	docker compose down -v

logs:
	docker compose logs -f

ps:
	docker compose ps

health:
	@curl -fsS http://localhost:8080/health && echo
	@curl -fsS http://localhost:8080/clock && echo

test:
	python -m pytest tests/unit -q
