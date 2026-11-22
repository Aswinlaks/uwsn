#!/usr/bin/env bash
# Code tour: opens each part of the project's code in VS Code at the line that does it. These are the files the demo
# and the pipeline run; the public repository (https://github.com/chethana100/uwsn) holds the study code at the path
# printed with each stop (the logging is there as a patch). Stops 14-18 (one-command pipeline, 14 Nov) are new and
# not yet in the repository; its copy of run_demo.py predates the 14 Nov fixes (map positions, tie rule).
#   ./code_tour.sh             list the stops
#   ./code_tour.sh 6           open stop 6 in VS Code
#   ./code_tour.sh 6 --print   show stop 6 in the terminal instead
#   ./code_tour.sh data        show the files of the most recently simulated demo network
set -u
cd "$(dirname "$0")" || exit 1
SIM=~/uwsn-runs/stageF_dev/ca_comparison_2026-10-23/simcopy/ns-3.41
PY=~/uwsn-runs/stageF_dev/method_dev_2026-10-28/code
EMU=~/uwsn-runs/stageF_dev/bpipe_dev
DEMO=$PWD
PL=$PWD/pipeline
RT=src/aqua-sim-ng/model/aqua-sim-routing-trustq-vbf.cc
CM=analysis/studies/ccmf_method/code

# number | title | file | line to open | lines to print | path in the repository
STOPS=(
"1|Network scenario: 100 nodes, insiders chosen at random, drop probability (C++)|$SIM/scratch/uwsn-trustq-attack.cc|277|151-155,277-284,339-340|scratch/uwsn-trustq-attack.cc"
"2|HH-VBF: inside the 400 m pipe? holding time (C++)|$SIM/$RT|1041|1041-1041,1059-1062,1109-1111,1120-1120|$RT"
"3|The attack: when the holding time ends, forward, cancel or drop (C++)|$SIM/$RT|1194|482-485,1194-1237|$RT"
"4|Logging added: what each node's own receiver decoded, OK or UNDEC (C++)|$SIM/src/aqua-sim-ng/model/aqua-sim-phy-cmn.cc|46|46-60,514-518|analysis/studies/study_c_channel_aware/frozen/phy_logging.patch"
"5|Observer records: MATCH or SILENT, from a node's own log (Python)|$EMU/bpipe_emulate.py|29|29-29,50-50,61-66,76-89|analysis/studies/study_a_confirmatory/bpipe_dev/bpipe_emulate.py"
"6|CCMF: all steps for one network (Python)|$PY/fv4.py|85|85-95,102-107|$CM/fv4.py"
"7|Step 1: clear-channel excess silence I(O,X) (Python)|$PY/md3.py|16|16-28|$CM/md3.py"
"8|Step 2: median fusion over all observers (Python)|$PY/md3.py|35|35-53|$CM/md3.py"
"9|Step 3: observer consistency filter, two rounds (Python)|$PY/md5.py|43|43-47|$CM/md5.py"
"10|Step 4: majority-corroborated silences (Python)|$PY/md6.py|17|17-46|$CM/md6.py"
"11|Step 5: threshold and tie rule; AUC, droppers caught, false alarms (Python)|$DEMO/run_demo.py|190|92-98,190-205|analysis/tools/demo/run_demo.py"
"12|Adapted published methods: Donega et al., Signori et al. (Python)|$PY/md.py|385|385-407,419-426|$CM/md.py"
"13|The demonstration program (Python)|$DEMO/run_demo.py|157|157-189|analysis/tools/demo/run_demo.py"
"14|One command: a setting becomes simulator options, networks run in parallel (Python)|$PL/pipeline.py|57|57-70,106-121|- (new)"
"15|Pipeline measures: AUC, caught and false alarms, matched 5%, bootstrap (Python)|$PL/pipeline.py|165|165-192|- (new)"
"16|Graphs of a run, in the report's figure style (Python)|$PL/plots.py|90|90-104|- (new)"
"17|Simulation video: read from the network's own logs (Python)|$PL/video.py|44|44-65,144-162|- (new)"
"18|Report figures redrawn from the stored results and compared (Python)|$PL/report_figures.py|56|56-78|- (new)"
)

show_lines() {  # file, ranges like 10-20,30-35
  awk -v r="$2" 'BEGIN { n = split(r, A, ","); for (i = 1; i <= n; i++) { split(A[i], B, "-"); lo[i] = B[1]; hi[i] = B[2] } }
    { for (i = 1; i <= n; i++) if (NR >= lo[i] && NR <= hi[i]) { if (NR == lo[i] && i > 1) print "  ..."; printf "%5d  %s\n", NR, $0; next } }' "$1"
}

data() {  # the first network of the latest demo run: the one its map and top-10 list show
  local f b cond rest seed rd
  f=$(ls -t out/demo_*.txt 2>/dev/null | head -1)
  [ -n "$f" ] || { echo "no demo run yet"; return 1; }
  b=$(basename "$f" .txt); b=${b#demo_}; cond=${b%%_[0-9]*}; rest=${b#"${cond}"_}; seed=${rest%%[-_]*}
  rd=runs/$cond/run_$seed
  [ -d "$rd" ] || { echo "no files for network $seed"; return 1; }
  echo "== Network $seed ($cond): files written by the simulator"
  ls -lh "$rd" | tail -n +2
  echo; echo "== Ground truth, read only by the evaluator after scoring: the first drops by insiders"
  grep -m3 "act=DROP" "$rd/stderr.log"
  echo; echo "== Receiver log of each node: decoded (OK) or undecodable (UNDEC)"
  grep -m2 "^\[PHYOBS\].*res=OK" "$rd/stderr.log"; grep -m1 "^\[PHYOBS\].*res=UNDEC" "$rd/stderr.log"
  echo; echo "== Observer records (first rows)"
  awk -F, 'NR == 1 { print "observer neighbour upstream source packet outcome"; next } NR <= 9 { print $2, $3, $4, $5, $6, $15 }' \
    "runs/$cond/O1_${cond}_run_$seed.csv" | column -t
}

if [ $# -eq 0 ]; then
  echo "Code tour (./code_tour.sh <number> opens it in VS Code; add --print to show it here)"
  for s in "${STOPS[@]}"; do IFS='|' read -r n t f l p r <<< "$s"; printf "  %2s  %s\n" "$n" "$t"; done
  echo "  data  Files of the most recently simulated demo network"
  exit 0
fi
[ "$1" = "data" ] && { data; exit $?; }
for s in "${STOPS[@]}"; do
  IFS='|' read -r n t f l p r <<< "$s"
  [ "$n" = "$1" ] || continue
  echo "== $n  $t"
  echo "   file: ${f/#"$HOME"/\~}  (line $l)"
  echo "   in the repository: $r"
  if [ "${2:-}" = "--print" ] || ! command -v code > /dev/null; then
    show_lines "$f" "$p"
  else
    code -r -g "$f:$l"
  fi
  exit 0
done
echo "no stop $1 (run ./code_tour.sh to list them)"; exit 1
