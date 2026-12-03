#!/usr/bin/env bash
# Wrapper for the scenario-extension copy simcopy2 (noise options and numNodes; defaults identical to the validated copy).
# usage: runargs_sc2.sh <outdir> <args...>   (tag fixed to v1)
set -u
ROOT="${UWSN_ROOT:-$(cd "$(dirname "$0")/../../../../.." && pwd)}"   # the repository checkout
out="$1"; shift
mkdir -p "$out" && cd "$out" || exit 1
LD_LIBRARY_PATH="$ROOT/build/lib" \
  "$ROOT/build/scratch/ns3.41-uwsn-trustq-attack-default" \
  --tag=v1 "$@" > stdout.log 2> stderr.log
echo "$out exit=$?"
