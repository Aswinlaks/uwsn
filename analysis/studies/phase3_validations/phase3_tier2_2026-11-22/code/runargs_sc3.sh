#!/usr/bin/env bash
# Wrapper for the Phase III Tier 2 simulator copy simcopy3 (= simcopy2 + [PHYS dev] fading losses, [CAD dev] channel-aware
# attack mode 3, [CLU dev] clustered insiders; every addition off by default). usage: runargs_sc3.sh <outdir> <args...>
set -u
out="$1"; shift
mkdir -p "$out" && cd "$out" || exit 1
LD_LIBRARY_PATH=/home/aswinlaks/uwsn-runs/stageF_dev/phase3_tier2_2026-11-22/simcopy3/ns-3.41/build/lib \
  /home/aswinlaks/uwsn-runs/stageF_dev/phase3_tier2_2026-11-22/simcopy3/ns-3.41/build/scratch/ns3.41-uwsn-trustq-attack-default \
  --tag=v1 "$@" > stdout.log 2> stderr.log
echo "$out exit=$?"
