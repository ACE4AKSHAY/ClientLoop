.PHONY: install migrate seed api web check
install:
	python -m pip install -r backend/requirements.txt
	npm --prefix apps/web ci
migrate:
	python scripts/migrate.py
seed:
	python scripts/seed.py
api:
	python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
web:
	npm --prefix apps/web run dev
check:
	cd backend && ruff check app tests && python -m pytest -q
	npm --prefix apps/web test
	npm --prefix apps/web run build
