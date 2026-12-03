#!/usr/bin/env bash
# Simulator wrapper used by the pipeline and the live dashboard when the traffic differs from the standard
# (--numSources, --packetRate). In this repository it runs the same build as runargs_sc2.sh: the scenario carries both
# sets of options, with the standard values as defaults.
# usage: runargs_live.sh <outdir> <args...>   (tag fixed to v1)
set -u
ROOT="${UWSN_ROOT:-$(cd "$(dirname "$0")/../../.." && pwd)}"   # the repository checkout
out="$1"; shift
mkdir -p "$out" && cd "$out" || exit 1
LD_LIBRARY_PATH="$ROOT/build/lib" \
  "$ROOT/build/scratch/ns3.41-uwsn-trustq-attack-default" \
  --tag=v1 "$@" > stdout.log 2> stderr.log
echo "$out exit=$?"
