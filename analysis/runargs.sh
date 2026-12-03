#!/usr/bin/env bash
# usage: runargs.sh <outdir> <args...>   (tag fixed to v1, run fixed by caller args)
set -u
ROOT="${UWSN_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"   # the repository checkout
out="$1"; shift
mkdir -p "$out" && cd "$out" || exit 1
LD_LIBRARY_PATH="$ROOT/build/lib" \
  "$ROOT/build/scratch/ns3.41-uwsn-trustq-attack-default" \
  --tag=v1 "$@" > stdout.log 2> stderr.log
echo "$out exit=$?"
