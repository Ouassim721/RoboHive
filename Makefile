# Les cibles sont toutes définies dans tools/tasks.py (une seule définition pour Windows et Linux).
PY ?= $(if $(wildcard .venv/Scripts/python.exe),.venv/Scripts/python.exe,.venv/bin/python)
TARGETS = setup data train test lint run demo experiments report frontend notebooks capture spade clean

.PHONY: $(TARGETS)
$(TARGETS):
	$(PY) tools/tasks.py $@
