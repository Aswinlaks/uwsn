#!/usr/bin/env bash
# Wrapper for the scenario-extension copy simcopy2 (noise options and numNodes; defaults identical to the validated copy).
# usage: runargs_sc2.sh <outdir> <args...>   (tag fixed to v1)
set -u
out="$1"; shift
mkdir -p "$out" && cd "$out" || exit 1
LD_LIBRARY_PATH=~/uwsn-runs/stageF_dev/method_dev_2026-10-28/simcopy2/ns-3.41/build/lib \
  ~/uwsn-runs/stageF_dev/method_dev_2026-10-28/simcopy2/ns-3.41/build/scratch/ns3.41-uwsn-trustq-attack-default \
  --tag=v1 "$@" > stdout.log 2> stderr.log
echo "$out exit=$?"
