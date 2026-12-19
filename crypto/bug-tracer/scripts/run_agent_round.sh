#!/usr/bin/env bash
# Helper for an external agent process.
# Usage: ./scripts/run_agent_round.sh [OptionA|OptionB|OptionC]
set -euo pipefail
cd "$(dirname "$0")/.."

echo "Build & test baseline..."
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DPQC_BUILD_TESTS=ON
cmake --build build -j
ctest --test-dir build --output-on-failure

echo "Baseline green. Agent may now target one vulnerability class."
echo "Remember: output only VULN / CAUSE / FIX / TEST"
