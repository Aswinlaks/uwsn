#!/usr/bin/env bash
# Wrapper for the Phase III Tier 5 simulator copy simcopy5 (= simcopy3 + [ONOFF dev] attack mode 4, off by default).
# usage: runargs_sc5.sh <outdir> <args...>
set -u
out="$1"; shift
mkdir -p "$out" && cd "$out" || exit 1
LD_LIBRARY_PATH=/home/aswinlaks/uwsn-runs/stageF_dev/phase3_tier5_2026-11-25/simcopy5/ns-3.41/build/lib \
  /home/aswinlaks/uwsn-runs/stageF_dev/phase3_tier5_2026-11-25/simcopy5/ns-3.41/build/scratch/ns3.41-uwsn-trustq-attack-default \
  --tag=v1 "$@" > stdout.log 2> stderr.log
echo "$out exit=$?"
