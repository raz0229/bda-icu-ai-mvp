SHELL := /bin/bash

.PHONY: up down logs rebuild smoke zip

up:
	docker compose --env-file .env up --build

down:
	docker compose down -v

logs:
	docker compose logs -f --tail=200

rebuild:
	docker compose build --no-cache

smoke:
	python scripts/smoke_test.py

zip:
	cd .. && zip -r bda_icu_ai_mvp.zip bda_icu_ai_mvp -x "*/__pycache__/*" "*.pyc" ".env"
