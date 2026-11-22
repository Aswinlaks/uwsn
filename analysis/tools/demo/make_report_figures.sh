#!/bin/sh
# Redraw every data figure of the report and the slides from the stored, locked results, with the scripts that drew them,
# and compare each with the copy in the report (see pipeline/report_figures.py).  ./make_report_figures.sh [--open]
cd "$(dirname "$0")" && PYTHONPATH="$(cd .. && pwd)/pylib" PYTHONDONTWRITEBYTECODE=1 exec python3 -B pipeline/report_figures.py "$@"
