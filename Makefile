.PHONY: up down health seed test
up:
	docker compose up --build
down:
	docker compose down
health:
	docker compose ps
seed:
	docker compose exec api python -m waveform.seed
test:
	python scripts/check_phase1.py
