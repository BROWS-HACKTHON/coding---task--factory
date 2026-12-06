#!/usr/bin/env bash
set -uo pipefail

cd /app
mkdir -p /logs/verifier
python3 /tests/run_verifier.py
