RATTLE_REPO ?= $(HOME)/rattle
.PHONY: test run studio-test workbench
test:
	python3 -I harness/test_harness.py
	python3 -I harness/test_alacarte.py
	python3 -I harness/test_crypto_books.py
run:
	RATTLE_REPO=$(RATTLE_REPO) python3 harness/agent_debugger_rattle.py --offline
studio-test:
	cd studio && npm install && npm test
workbench:
	$(MAKE) -C workbench serve
