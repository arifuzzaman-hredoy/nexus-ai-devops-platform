.PHONY: help setup sync train run test lint fmt cov up up-full down logs ps smoke tf-validate helm-lint k8s-render security clean

UV ?= uv
COMPOSE ?= docker compose
PROJECT := nexus-ai

help:
	@echo "NEXUS AI targets:"
	@echo "  make setup       sync deps, train baseline model, create .env"
	@echo "  make test        run the full pytest suite"
	@echo "  make run         run the API with reload on :8000"
	@echo "  make up          build + start core containers (api, postgres, redis, chroma)"
	@echo "  make up-full     core + observability + mlops profiles"
	@echo "  make smoke       run HTTP smoke tests against localhost:8000"
	@echo "  make tf-validate terraform fmt + validate (no AWS changes)"
	@echo "  make helm-lint   lint and render the Helm chart"
	@echo "  make security    run available security scanners"

setup: sync train
	@test -f .env || cp .env.example .env

sync:
	$(UV) sync --extra dev --extra ml

train:
	$(UV) run python -m ml.training.train --output-dir artifacts/models --tracking-uri file:./mlruns

run:
	$(UV) run uvicorn app.main:app --app-dir services/api --reload --port 8000

test:
	$(UV) run pytest

cov:
	$(UV) run pytest --cov=services/api/app --cov=automation/nexus_automation --cov=ml --cov-report=term-missing

lint:
	$(UV) run ruff check .
	$(UV) run ruff format --check .
	$(UV) run mypy services/api/app automation/nexus_automation ml

fmt:
	$(UV) run ruff check --fix .
	$(UV) run ruff format .

up:
	$(COMPOSE) up -d --build postgres redis chroma api

up-full:
	$(COMPOSE) --profile observability --profile mlops up -d --build

down:
	$(COMPOSE) --profile observability --profile mlops down

logs:
	$(COMPOSE) logs -f api

ps:
	$(COMPOSE) ps

smoke:
	bash scripts/linux/smoke_test.sh http://localhost:8000

tf-validate:
	terraform -chdir=infra/terraform/envs/dev fmt -check -recursive
	terraform -chdir=infra/terraform/envs/dev init -backend=false -input=false
	terraform -chdir=infra/terraform/envs/dev validate

helm-lint:
	helm lint infra/helm/nexus-ai
	helm template nexus infra/helm/nexus-ai --namespace nexus-ai --set secrets.create=true --set secrets.apiKey=dev-local-key > /dev/null

k8s-render:
	kubectl kustomize infra/kubernetes/overlays/local > /dev/null

security:
	bash scripts/linux/security_scan.sh

clean:
	rm -rf .pytest_cache .mypy_cache .ruff_cache htmlcov coverage.xml
	docker compose down --remove-orphans
