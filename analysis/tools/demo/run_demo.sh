#!/bin/sh
# Live demo of CCMF (see run_demo.py --help).
cd "$(dirname "$0")" && UWSN_ROOT="$(cd ../../.. && pwd)" && . "$UWSN_ROOT/analysis/uwsn_env.sh" && PYTHONDONTWRITEBYTECODE=1 exec python3 -B run_demo.py "$@"
