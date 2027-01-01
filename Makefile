UV ?= uv
PYTHON ?= python3

.PHONY: install test test-offline lint run run-mcp-local demo config schema metadata build

install:
	$(UV) sync --locked

test:
	$(UV) run --locked python -m unittest discover -s tests -v

test-offline:
	$(PYTHON) -S -m unittest discover -s tests -v

lint:
	$(UV) run --locked ruff check sentencekit scripts tests server.py __main__.py

run: run-mcp-local

run-mcp-local:
	@$(UV) run --locked sentencekit-mcp

demo:
	$(PYTHON) -S . demo

config:
	@$(UV) run --locked python . config

metadata:
	$(PYTHON) scripts/export_metadata.py

schema:
	$(PYTHON) -S . schema > tools.json

build:
	$(UV) build --wheel
