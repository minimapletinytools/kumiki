.PHONY: help setup test test-verbose test-gui test-cov typecheck typecheck-watch clean profile stepout pattern-index docs docs-serve

# Local build output directory for `make docs`; CI overrides this to land the
# build inside the Astro site's output dir, e.g. `make docs SITE_DIR=website/dist/docs`.
SITE_DIR ?= site

help:
	@echo "🦒 Kumiki Development Commands"
	@echo "=================================="
	@echo ""
	@echo "  make setup           - Setup development environment (create venv and install deps with uv)"
	@echo "  make test            - Run all tests"
	@echo "  make test-verbose    - Run tests with verbose output"
	@echo "  make test-cov        - Run tests with coverage report"
	@echo "  make typecheck       - Run type checking with ty"
	@echo "  make typecheck-watch - Run type checking in watch mode"
	@echo "  make clean           - Remove build artifacts and cache files"
	@echo "  make profile         - Profile all patterns (or PATTERNS='oscarshed kumiki')"
	@echo "  make stepout         - Export STEP files (or PATTERN=kumiki)"
	@echo "  make docs            - Build the documentation site (mkdocs) into site/ (override with SITE_DIR=...)"
	@echo "  make docs-serve      - Serve the documentation site locally with live-reload"
	@echo ""

setup:
	uv sync --group dev
	uv run python tools/build_pattern_index.py

test:
	uv run --group dev python -m pytest tests/ -n auto --dist worksteal

test-verbose:
	uv run --group dev python -m pytest tests/ -v

test-gui:
	uv run --group dev python -m pytest tests/ -m gui

test-cov:
	uv run --group dev python -m pytest tests/ --cov=kumiki --cov-report=html --cov-report=term-missing
	@echo ""
	@echo "✅ Coverage report generated in htmlcov/index.html"

typecheck:
	uv run ty check
	@echo ""
	@echo "✅ Type checking complete"

typecheck-watch:
	uv run ty check --watch

profile:
	uv run python tools/test_profiling.py $(PATTERNS)

stepout:
	uv run python tools/test_step_output.py $(PATTERN)

pattern-index:
	uv run python tools/build_pattern_index.py
	@echo "✅ kumiki/_pattern_index.json regenerated"

docs:
	uv run --only-group docs mkdocs build --site-dir $(SITE_DIR)
	@echo ""
	@echo "✅ Documentation built in $(SITE_DIR)/"

docs-serve:
	uv run --only-group docs mkdocs serve

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	rm -rf htmlcov/ .coverage
	@echo "✅ Clean complete"

