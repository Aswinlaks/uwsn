# Installation guide

## Requirements

| Component | Version used by the project |
|---|---|
| Operating system | Ubuntu 22.04 (native or under WSL2) |
| C++ toolchain | g++ with C++17 support, CMake 3.13 or later, Ninja or Make |
| Python | 3.10 (for `./ns3` and the analysis scripts) |
| Python packages | NumPy 1.23.5 (analysis); matplotlib (figures only) |
| Git | with submodule support |

Install the build tools on Ubuntu:

```
sudo apt update
sudo apt install -y g++ cmake ninja-build python3 python3-pip git
python3 -m pip install numpy==1.23.5
```

## 1. Get the code

The Aqua-Sim-NG module is a git submodule, so clone with `--recurse-submodules`:

```
git clone --recurse-submodules https://github.com/chethana100/uwsn.git
cd uwsn
```

If you already cloned without it, run `git submodule update --init --recursive`.

## 2. Configure and build

The project used the default build profile with examples and tests enabled:

```
./ns3 configure --enable-examples --enable-tests
./ns3 build
```

The first build takes a while. The scenario is compiled from `scratch/uwsn-trustq-attack.cc` into the target
`uwsn-trustq-attack`.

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
writes `stdout.log` and `stderr.log`, but contains the absolute build path of the authors' machine. Adapt its two paths
before using it elsewhere.

## Next steps

- [REPRODUCING.md](REPRODUCING.md): the conditions and seeds of each study.
- [`analysis/studies/`](../analysis/studies/README.md): the analysis code of Studies A, B and C.
