#!/bin/sh
# Runs the four frozen Tier 1 parts once, one after another (no simulation runs meanwhile), then their reports.
cd "$(dirname "$0")/code" || exit 1
for part in ablation time cost theory; do
  date -Iseconds > ../out/${part}_started.txt
  python3 -B ft1_$part.py evaluate > ../out/${part}_evaluate.log 2>&1; rc=$?
  { date -Iseconds; echo "exit $rc"; } > ../out/${part}_finished.txt
  if [ $rc -eq 0 ]; then python3 -B ft1_$part.py report > ../out/${part}_report.log 2>&1; fi
done
echo all-done > ../out/ALL_FINISHED.txt
