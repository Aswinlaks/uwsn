# Shared environment of the project's run scripts (sourced; the caller sets UWSN_ROOT to this repository checkout).
# It points the analysis code at this checkout (analysis/runtime) instead of the original project machine's folders,
# and puts the pinned Python packages (installed by ./setup.sh into analysis/.pylib) first on the Python path.
export UWSN_ROOT
export UWSN_RUNS="$UWSN_ROOT/analysis/runtime"
export PYTHONPATH="$UWSN_ROOT/analysis/.pylib${PYTHONPATH:+:$PYTHONPATH}"
if [ ! -x "$UWSN_ROOT/build/scratch/ns3.41-uwsn-trustq-attack-default" ] || [ ! -d "$UWSN_ROOT/analysis/.pylib/matplotlib" ]; then
  echo "This checkout is not set up yet: run ./setup.sh in $UWSN_ROOT first (once; about 15-30 minutes)." >&2
  return 1 2>/dev/null || exit 1
fi
