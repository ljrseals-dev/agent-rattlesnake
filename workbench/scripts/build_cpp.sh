#!/usr/bin/env bash
# Build the C++23 workbench.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/cpp"

CXX="${CXX:-g++}"
echo "Building with: $CXX -std=c++23 -O2"
$CXX -std=c++23 -O2 agent_debugger.cpp -o agent_debugger
echo "Binary: $ROOT/cpp/agent_debugger"
echo "Run with: ./cpp/agent_debugger"
