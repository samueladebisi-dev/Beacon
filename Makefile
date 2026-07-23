.PHONY: setup seed run test eval web
setup:
	python -m venv .venv && .venv/bin/pip install -r backend/requirements.txt -r backend/requirements-dev.txt
	cd frontend && npm install
seed:
	cd backend && ../.venv/bin/python -m scripts.seed
run:
	cd backend && ../.venv/bin/uvicorn app.main:app --reload --port 8000
web:
	cd frontend && npm run dev
test:
	cd backend && ../.venv/bin/python -m pytest -q && cd ../frontend && npm test
eval:
	cd backend && ../.venv/bin/python -m scripts.run_eval --json ../benchmarks/results-v1.json
