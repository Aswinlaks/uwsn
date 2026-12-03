#!/usr/bin/env bash
# One-time setup of a fresh checkout: checks the tools, installs the pinned Python packages into analysis/.pylib and
# builds the simulator (ns-3.41 with Aqua-Sim-NG; only the modules the project uses). Safe to run again.
#   ./setup.sh            JOBS=2 ./setup.sh   (fewer parallel compile jobs if the computer has little memory)
set -eu
cd "$(dirname "$0")"
say() { printf '\033[1m%s\033[0m\n' "$*"; }
need() { command -v "$1" >/dev/null 2>&1 || { echo "Missing: $1. Install it first: $2 (see project/INSTALL.md)" >&2; exit 1; }; }
need g++ "sudo apt install build-essential"
need cmake "sudo apt install cmake"
need python3 "sudo apt install python3"
python3 -m pip --version >/dev/null 2>&1 || { echo "Missing: pip for python3. Install it first: sudo apt install python3-pip" >&2; exit 1; }
PYV=$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')
case "$PYV" in
  3.8|3.9|3.10|3.11) ;;
  *) echo "Python $PYV found, but the pinned numpy 1.23.5 needs Python 3.8-3.11 (Ubuntu 22.04 has 3.10; see project/INSTALL.md)." >&2; exit 1;;
esac
say "1/3  Python packages -> analysis/.pylib"
python3 -m pip install --quiet --disable-pip-version-check --upgrade --target analysis/.pylib -r analysis/requirements.txt
say "2/3  Configure ns-3.41 (default build profile; Aqua-Sim-NG and applications only)"
./ns3 configure --build-profile=default --disable-examples --disable-tests --enable-modules='aqua-sim-ng;applications'
say "3/3  Build the simulation scenario (about 15-30 minutes the first time)"
./ns3 build -j "${JOBS:-4}" uwsn-trustq-attack
say "Setup finished. Try the whole project on two networks:"
echo "  analysis/tools/demo/run_pipeline.sh --networks 2 --video none"
