#!/usr/bin/env bash
# Copy of the Study C wrapper (runargs_ca.sh) pointing at the same INSTRUMENTED development simulator copy.
# usage: runargs_md.sh <outdir> <args...>   (tag fixed to v1)
set -u
out="$1"; shift
mkdir -p "$out" && cd "$out" || exit 1
LD_LIBRARY_PATH=~/uwsn-runs/stageF_dev/ca_comparison_2026-10-23/simcopy/ns-3.41/build/lib \
  ~/uwsn-runs/stageF_dev/ca_comparison_2026-10-23/simcopy/ns-3.41/build/scratch/ns3.41-uwsn-trustq-attack-default \
  --tag=v1 "$@" > stdout.log 2> stderr.log
echo "$out exit=$?"
