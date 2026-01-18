.PHONY: help install dev-install run ingest test eval lint format docker-build docker-up docker-down clean

# Default target
help:
	@echo "Blossom Banking Helper - Available Commands"
	@echo ""
	@echo "Setup:"
	@echo "  make install       Install production dependencies"
	@echo "  make dev-install   Install development dependencies"
	@echo ""
	@echo "Development:"
	@echo "  make run           Run the API server locally"
	@echo "  make ingest        Run the data ingestion pipeline"
	@echo "  make test          Run the test suite"
	@echo "  make eval          Run the evaluation script"
	@echo "  make lint          Run linting checks"
	@echo "  make format        Format code with ruff"
	@echo ""
	@echo "Docker:"
	@echo "  make docker-build  Build the Docker image"
	@echo "  make docker-up     Start the Docker container"
	@echo "  make docker-down   Stop the Docker container"
	@echo ""
	@echo "Cleanup:"
	@echo "  make clean         Remove build artifacts and cache"

# Setup
install:
	pip install -r requirements.txt

dev-install:
	pip install -e ".[dev]"

# Development
run:
	python -m uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000

ingest:
	python scripts/ingest.py

test:
	pytest tests/ -v --cov=src --cov-report=term-missing

eval:
	python scripts/eval.py

lint:
	ruff check src/ tests/ scripts/
	mypy src/

format:
	ruff format src/ tests/ scripts/
	ruff check --fix src/ tests/ scripts/

# Docker
docker-build:
	docker build -t blossom-banking-helper .

docker-up:
	docker compose up -d

docker-down:
	docker compose down

docker-logs:
	docker compose logs -f

# Cleanup
clean:
	rm -rf __pycache__ .pytest_cache .mypy_cache .ruff_cache
	rm -rf src/__pycache__ tests/__pycache__ scripts/__pycache__
	rm -rf src/**/__pycache__
	rm -rf *.egg-info
	rm -rf chroma_db
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
