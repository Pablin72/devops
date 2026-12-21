.PHONY: help install test test-unit test-integration test-smoke lint fmt typecheck security deps-outdated check run jwt docker-build docker-scan tf-fmt tf-validate clean

PYTHON ?= $(shell if [ -x /opt/homebrew/bin/python3.12 ]; then echo /opt/homebrew/bin/python3.12; else which python3; fi)
VENV ?= .venv
BIN := $(VENV)/bin
IMAGE_NAME ?= devops-service
IMAGE_TAG ?= local

help: ## Show available Make targets
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

install: ## Create virtualenv and install runtime + dev dependencies
	@test -d $(VENV) || $(PYTHON) -m venv $(VENV)
	$(BIN)/pip install --upgrade pip
	$(BIN)/pip install -e ".[dev]"

test: ## Run unit + integration tests with branch coverage (>= 90%)
	$(BIN)/pytest -m "not smoke" --cov=src --cov-branch --cov-report=term-missing --cov-report=xml:coverage.xml --cov-fail-under=90

test-unit: ## Run unit tests only
	$(BIN)/pytest -m unit

test-integration: ## Run integration tests only
	$(BIN)/pytest -m integration

test-smoke: ## Run smoke tests against deployed BASE_URL
	$(BIN)/pytest -m smoke --no-cov

lint: ## Run ruff lint, format check, and strict mypy type checking
	$(BIN)/ruff check src tests scripts
	$(BIN)/ruff format --check src tests scripts
	$(BIN)/mypy src tests scripts

fmt: ## Auto-format and auto-fix lint issues
	$(BIN)/ruff check --fix src tests scripts
	$(BIN)/ruff format src tests scripts

typecheck: ## Run strict mypy type checking
	$(BIN)/mypy src tests scripts

security: ## Run SAST (bandit), dependency CVE audit (pip-audit), outdated report, and secret check
	$(BIN)/bandit -c pyproject.toml -r src scripts
	$(BIN)/pip-audit --strict --skip-editable
	@$(MAKE) --no-print-directory deps-outdated
	@if command -v gitleaks >/dev/null 2>&1; then \
		gitleaks detect --source . --no-banner --redact; \
	else \
		echo "INFO: gitleaks not installed locally (enforced in GitHub Actions security job)."; \
	fi

deps-outdated: ## Report outdated Python packages in virtualenv
	@echo "==> Checking outdated Python dependencies..."
	@$(BIN)/pip list --outdated --format=columns || true

check: lint security test ## Run lint, security, and tests with coverage

run: ## Run microservice locally on port 8080
	$(BIN)/uvicorn --factory devops_service.main:create_app --host 0.0.0.0 --port 8080 --reload

jwt: ## Generate a unique JWT for testing POST /DevOps
	$(BIN)/python scripts/generate_jwt.py

docker-build: ## Build container image
	docker build -t $(IMAGE_NAME):$(IMAGE_TAG) .

docker-scan: ## Scan container image for vulnerabilities with trivy
	trivy image --exit-code 1 --severity HIGH,CRITICAL $(IMAGE_NAME):$(IMAGE_TAG)

tf-fmt: ## Check Terraform formatting
	terraform fmt -check -recursive infra

tf-validate: ## Validate Terraform environments and module
	terraform -chdir=infra/bootstrap init -backend=false -input=false >/dev/null && terraform -chdir=infra/bootstrap validate
	terraform -chdir=infra/shared init -backend=false -input=false >/dev/null && terraform -chdir=infra/shared validate
	terraform -chdir=infra/environments/dev init -backend=false -input=false >/dev/null && terraform -chdir=infra/environments/dev validate
	terraform -chdir=infra/environments/prod init -backend=false -input=false >/dev/null && terraform -chdir=infra/environments/prod validate

clean: ## Remove local caches and coverage reports
	rm -rf .pytest_cache .mypy_cache .ruff_cache htmlcov coverage.xml .coverage bandit-report.json
