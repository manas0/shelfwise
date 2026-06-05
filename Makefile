.PHONY: install test run seed clean

install:
	python -m pip install -e ".[dev]"

test:
	pytest

run:
	shelfwise serve --db shelfwise.db --host 127.0.0.1 --port 8000

seed:
	shelfwise init --db shelfwise.db
	shelfwise seed --db shelfwise.db

clean:
	rm -f shelfwise.db
	rm -rf .pytest_cache build dist *.egg-info src/*.egg-info
