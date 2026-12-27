#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export FC24_HOME="${FC24_HOME:-$(mktemp -d)/network}"
export PYTHONPATH="$PWD:${PYTHONPATH:-}"
unset FC24_REPORT
(cd blockchain/gateway && npm ci && npm run build)
python blockchain/native/network.py python -m tests.live_fabric
python blockchain/native/network.py python -m tests.reopen_fabric
echo "Results in $FC24_HOME/report.json"
