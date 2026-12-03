# Installation guide

## Requirements

| Component | Version used by the project |
|---|---|
| Operating system | Ubuntu 22.04 (native or under WSL2) |
| C++ toolchain | g++ with C++17 support, CMake 3.13 or later, Ninja or Make |
| Python | 3.10 (for `./ns3` and the analysis scripts) |
| Python packages | NumPy 1.23.5, matplotlib 3.10.9, Pillow 12.3.0, imageio-ffmpeg 0.7.0 (pinned in `analysis/requirements.txt`; `./setup.sh` installs them into `analysis/.pylib`) |
| Git | any recent version |

Install the build tools on Ubuntu:

```
sudo apt update
sudo apt install -y build-essential cmake ninja-build python3 python3-pip git
```

The pinned NumPy needs Python 3.8 to 3.11. Ubuntu 24.04 ships Python 3.12, so use Ubuntu 22.04 there (for WSL:
`wsl --install -d Ubuntu-22.04`).

## 1. Get the code

Everything, including the Aqua-Sim-NG module, is in the repository:

```
git clone https://github.com/Aswinlaks/uwsn.git
cd uwsn
```

## 2. Set up (once)

```
./setup.sh
```

It checks the tools, installs the pinned Python packages into `analysis/.pylib` and builds the simulator with the
settings every run of the project used:

```
./ns3 configure --build-profile=default --disable-examples --disable-tests --enable-modules='aqua-sim-ng;applications'
./ns3 build uwsn-trustq-attack
```

The first build takes about 15-30 minutes. If the computer has little memory, use fewer parallel jobs:
`JOBS=2 ./setup.sh`. The scenario is compiled from `scratch/uwsn-trustq-attack.cc` into
`build/scratch/ns3.41-uwsn-trustq-attack-default`.

## 3. Check the scenario

```
./ns3 run "uwsn-trustq-attack --PrintHelp" --no-build
```

This lists the scenario options, among them `--run`, `--tag`, `--routing`, `--priorityScale`, `--attackerFraction`
and `--dropProbability`.

## 4. Run one simulation

```
mkdir -p out/run_41
./ns3 run "uwsn-trustq-attack --tag=v1 --run=41 --routing=trustq --priorityScale=0 --attackerFraction=0.2 --dropProbability=0.75" --cwd=out/run_41
```

The run directory then holds `v1_41.tr` (trace), `v1_41_meta.csv`, `v1_41_trust.csv`, `v1_41_observed.csv`,
`v1_41_energy.csv` and `v1_41_mobility.csv`. The program's log messages (including the decision log used by the
evaluator) are printed to the terminal; redirect them to a file if you want to keep them.

`analysis/runargs.sh` is the wrapper the authors used for every run; it calls the same program with `--tag=v1` and
writes `stdout.log` and `stderr.log` (usage: `analysis/runargs.sh <outdir> --run=41 --routing=trustq --priorityScale=0 ...`).

## 5. Run the whole project

```
analysis/tools/demo/run_pipeline.sh --networks 2 --video none     # a short first test (about 20 s)
analysis/tools/demo/run_pipeline.sh                               # the standard run: 12 networks with the video
```

See [analysis/tools/demo/HOW_TO_RUN.md](../analysis/tools/demo/HOW_TO_RUN.md) for every option, the quick demo, the
live dashboard and the VS Code tasks.

## Next steps

- [REPRODUCING.md](REPRODUCING.md): the conditions and seeds of each study.
- [`analysis/studies/`](../analysis/studies/README.md): the analysis code of Studies A, B and C.
