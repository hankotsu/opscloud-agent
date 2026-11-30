.PHONY: install data tasks test lint fmt zip run ask eval-local eval-bedrock docker tf-init tf-plan tf-apply docs

PY ?= python3

install:  ## Entorno virtual + dependencias de desarrollo
	$(PY) -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt

data:  ## Regenera el dataset sintético (determinístico)
	$(PY) data/generate_dataset.py --seed 42

tasks:  ## Regenera eval/tasks.jsonl desde el dataset
	$(PY) eval/generate_tasks.py

test:  ## Pruebas unitarias y de integración local
	$(PY) -m pytest --cov=tools --cov=orchestrator --cov-report=term-missing

lint:
	ruff check .

fmt:
	ruff format . && ruff check --fix . && terraform -chdir=infra/terraform fmt -recursive && terraform -chdir=infra/bootstrap fmt

zip:  ## Paquete de las Lambdas de tools
	$(PY) scripts/build_lambda_zip.py

run:  ## API local en :8080 (proveedor según .env)
	uvicorn orchestrator.app.main:app --reload --port 8080

ask:  ## make ask Q="¿Cuántas instancias hay en PROD?"
	$(PY) -m orchestrator.cli "$(Q)"

eval-local:  ## Eval con Ollama (router small-first)
	$(PY) eval/run_eval.py --provider ollama

eval-bedrock:  ## Eval con Bedrock (router small-first)
	$(PY) eval/run_eval.py --provider bedrock

docker:
	docker build -t opscloud-orchestrator:local . && trivy image --severity HIGH,CRITICAL --ignore-unfixed opscloud-orchestrator:local

tf-init:
	terraform -chdir=infra/terraform init -backend-config=backend.hcl

tf-plan: zip
	terraform -chdir=infra/terraform plan

tf-apply: zip
	terraform -chdir=infra/terraform apply

docs:  ## Regenera el catálogo de tools desde los esquemas
	$(PY) scripts/gen_tools_doc.py
