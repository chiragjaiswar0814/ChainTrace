PYTHON ?= python3
PIP ?= pip3

install:
	$(PIP) install -r requirements.txt

run:
	bash run.sh

test:
	$(PYTHON) -m pytest -q
