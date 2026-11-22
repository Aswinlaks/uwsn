#!/bin/sh
# The whole project in one command: ns-3 simulation -> passive observers -> CCMF and the adapted published methods ->
# this run's results, graphs and simulation video in results/<run>/.  Options: ./run_pipeline.sh --help
cd "$(dirname "$0")" && PYTHONDONTWRITEBYTECODE=1 exec python3 -B pipeline/pipeline.py "$@"
