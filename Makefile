.PHONY: setup run test clean

setup:
	bash scripts/setup.sh

run:
	bash scripts/run.sh

test:
	. .venv/bin/activate && pytest -v

clean:
	rm -rf .venv __pycache__ .pytest_cache data/*.duckdb data/*.db
