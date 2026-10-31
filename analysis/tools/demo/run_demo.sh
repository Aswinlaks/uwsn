#!/bin/sh
# Live demo of CCMF (see run_demo.py --help).
cd "$(dirname "$0")" && PYTHONDONTWRITEBYTECODE=1 exec python3 -B run_demo.py "$@"
