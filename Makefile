.PHONY: install index serve-mcp serve-api test lint typecheck build-extension publish eval clean docker-build docker-run

install:
	pip install -e ".[dev,openai,ollama]"

index:
	contextpilot index .

serve-mcp:
	contextpilot serve --mcp

serve-api:
	contextpilot serve --api --port 8765

test:
	pytest tests/unit tests/integration -v --cov=contextpilot --cov-report=term-missing

eval:
	python -m tests.eval.run_eval

lint:
	ruff check contextpilot tests

typecheck:
	mypy contextpilot

build-extension:
	cd extension && npm install && npm run build && npx vsce package

publish:
	python -m build
	twine upload dist/*
	cd extension && npx vsce publish

clean:
	rm -rf dist build *.egg-info .pytest_cache .mypy_cache .ruff_cache htmlcov .coverage
	rm -rf extension/out extension/dist extension/webview-dist extension/node_modules

docker-build:
	docker compose build

docker-run:
	docker compose up
