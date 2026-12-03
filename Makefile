PYTHON ?= python
COMPOSE_FILE := docker/docker-compose.yml

.PHONY: setup data train explain api ui ui-streamlit test lint docker-up docker-down

setup:
	$(PYTHON) -m pip install --upgrade pip
	$(PYTHON) -m pip install -r requirements.txt
	npm --prefix frontend install

data:
	$(PYTHON) -m src.data.build_dataset

train:
	$(PYTHON) -m scripts.run_training_pipeline

explain:
	$(PYTHON) -m src.explain.business_mapper

api:
	$(PYTHON) -m uvicorn api.main:app --reload --port 8000

ui:
	npm --prefix frontend run dev

ui-streamlit:
	$(PYTHON) -m streamlit run ui/app.py --server.port 8501

test:
	$(PYTHON) -m pytest -v
	npm --prefix frontend test

lint:
	$(PYTHON) -m ruff check src api ui tests scripts
	npm --prefix frontend run build

docker-up:
	docker compose -f $(COMPOSE_FILE) up --build -d

docker-down:
	docker compose -f $(COMPOSE_FILE) down
