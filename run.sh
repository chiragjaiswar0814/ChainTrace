#!/usr/bin/env bash
set -euo pipefail

export CHAINTRACE_DEMO_MODE=${CHAINTRACE_DEMO_MODE:-1}
export CHAINTRACE_SECRET_KEY=${CHAINTRACE_SECRET_KEY:-"change-me-in-production"}

python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
