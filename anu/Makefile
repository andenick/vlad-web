.PHONY: all validate rebuild clean

PYTHON ?= python

all: validate

# Validate everything the repo ships (no external data needed).
validate:
	$(PYTHON) scripts/V01_validate.py

# Rebuild the inventory — needs the research workspace's master catalog:
#   make rebuild CATALOG=/path/to/HDARP_MASTER_CATALOG.csv
CATALOG ?=
rebuild:
	$(PYTHON) scripts/P01_rebuild_inventory.py --catalog $(CATALOG) --compare

clean:
	rm -rf data
