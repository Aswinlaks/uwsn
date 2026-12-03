#!/bin/sh
# Redraw every data figure of the report and the slides from the stored, locked results, with the scripts that drew them,
# and compare each with the copy in the report (see pipeline/report_figures.py).  ./make_report_figures.sh [--open]
cd "$(dirname "$0")" && UWSN_ROOT="$(cd ../../.. && pwd)" && . "$UWSN_ROOT/analysis/uwsn_env.sh" || exit 1
if [ ! -d "$UWSN_RUNS/stageF_dev/external_review_2026-11-16" ]; then
  echo "This task redraws the report's figures from the project's stored simulation results and compares them with the"
  echo "copies in the report. Those results and the report are not in this repository, so the task runs only on the"
  echo "project machine. Everything else (pipeline, demo, dashboard, video) runs from this checkout."
  exit 1
fi
PYTHONPATH="$(cd .. && pwd)/pylib${PYTHONPATH:+:$PYTHONPATH}" PYTHONDONTWRITEBYTECODE=1 exec python3 -B pipeline/report_figures.py "$@"
