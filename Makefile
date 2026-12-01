.PHONY: install check test demo
install:
	uv sync --frozen
check:
	uv run ruff check src tests
	uv run ruff format --check src tests
test:
	uv run pytest --cov=faultline --cov-report=term-missing
demo:
	uv run faultline --scenario transient
experiment:
	uv run python examples/failure_matrix.py
