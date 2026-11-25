PYTHON ?= python3
RUN = PYTHONPATH=src $(PYTHON) -m
OUT = out

.PHONY: install test spec copy div task examples all clean

all: test spec copy div task examples

install:
	$(PYTHON) -m pip install -r requirements.txt

test:
	$(PYTHON) -m pytest -v

$(OUT):
	mkdir -p $(OUT)

spec: | $(OUT)
	$(RUN) uvm.assembler programs/spec_test.json $(OUT)/spec.bin --test

copy: | $(OUT)
	$(RUN) uvm.assembler programs/copy_array.json $(OUT)/copy.bin
	$(RUN) uvm.interpreter $(OUT)/copy.bin $(OUT)/copy.csv 100-204
	@echo "Скопированные значения:" && tail -n 5 $(OUT)/copy.csv

div: | $(OUT)
	$(RUN) uvm.assembler programs/div_test.json $(OUT)/div.bin
	$(RUN) uvm.interpreter $(OUT)/div.bin $(OUT)/div.csv 10-15
	@cat $(OUT)/div.csv

task: | $(OUT)
	$(RUN) uvm.assembler programs/vector_div.json $(OUT)/vector_div.bin
	$(RUN) uvm.interpreter $(OUT)/vector_div.bin \
		$(OUT)/vector_div.csv 300-319
	@cat $(OUT)/vector_div.csv

examples: | $(OUT)
	@for spec in example1_multiples:0-19 example2_boundary:1000-1019 \
		example3_large:8182-8201; do \
		name=$${spec%%:*}; range=$${spec#*:}; \
		echo "== $$name ($$range)"; \
		$(RUN) uvm.assembler examples/$$name.json $(OUT)/$$name.bin; \
		$(RUN) uvm.interpreter $(OUT)/$$name.bin \
			$(OUT)/$$name.csv $$range; \
	done

clean:
	rm -rf $(OUT) .pytest_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
