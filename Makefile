PYTHON ?= python3
VENV_PY := .venv/bin/python
INPI_ARCHIVE ?= data/sources/stock_RNE_comptes_annuels_NIVEAU1_20260320_1400.zip
SIRENE_SOURCE ?= data/sources/sirene_historique_20261201.parquet
BODACC_SOURCES := $(addprefix data/sources/bodacc_collective_,2017.csv.gz 2018.csv.gz 2019.csv.gz 2020.csv.gz 2021.csv.gz 2022.csv.gz 2023.csv.gz 2024_2025.csv.gz 2026.csv.gz)

.PHONY: setup check-inputs verify-sources reproduce prepare notebook package-models deliverables verify-cart test serve

setup:
	$(PYTHON) -m venv .venv
	$(VENV_PY) -m pip install -r requirements.txt

check-inputs:
	@test -n "$(INPI_ARCHIVE)" && test -f "$(INPI_ARCHIVE)" || (echo "Archive INPI absente dans data/sources" && exit 1)
	@test -f "$(SIRENE_SOURCE)" || (echo "Historique Sirene absent : $(SIRENE_SOURCE)" && exit 1)
	@for source in $(BODACC_SOURCES); do test -f "$$source" || (echo "Export BODACC absent : $$source" && exit 1); done

verify-sources:
	$(VENV_PY) batch/check_sources.py

reproduce: setup check-inputs
	$(VENV_PY) batch/pipeline.py build --archive "$(INPI_ARCHIVE)" --sirene-source "$(SIRENE_SOURCE)" --bodacc-sources $(BODACC_SOURCES)
	$(VENV_PY) batch/prepare_models.py
	$(VENV_PY) batch/verify_cart_config.py
	$(VENV_PY) batch/run_notebook.py
	$(VENV_PY) batch/package_models.py

prepare:
	$(VENV_PY) batch/prepare_models.py

verify-cart:
	$(VENV_PY) batch/verify_cart_config.py

notebook:
	$(VENV_PY) batch/run_notebook.py

package-models:
	$(VENV_PY) batch/package_models.py

deliverables:
	$(VENV_PY) batch/build_deliverables.py

test:
	$(VENV_PY) -m unittest discover -s tests

serve:
	$(VENV_PY) -m uvicorn app.main:app --host 127.0.0.1 --port 8000
