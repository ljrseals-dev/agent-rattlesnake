.PHONY: serve build-cpp run-cpp clean zip help

help:
	@echo "Targets:"
	@echo "  make serve      - serve the browser workbench (default port 8765)"
	@echo "  make build-cpp  - compile the C++23 CLI"
	@echo "  make run-cpp    - build and run the C++23 CLI"
	@echo "  make zip        - recreate the distribution zip"
	@echo "  make clean      - remove build artifacts"

serve:
	@bash scripts/serve.sh

build-cpp:
	@bash scripts/build_cpp.sh

run-cpp: build-cpp
	@./cpp/agent_debugger

zip:
	@cd .. && zip -r agent-debug-telemetry-workbench.zip agent-debug-telemetry-workbench \
	  -x "*/agent_debugger" -x "*/*.o" -x "*/*~"
	@echo "Created ../agent-debug-telemetry-workbench.zip"

clean:
	@rm -f cpp/agent_debugger cpp/*.o
	@echo "Cleaned"
