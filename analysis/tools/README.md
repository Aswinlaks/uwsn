# Demonstration, video and figure tools

The tools as they were run on the project machine. In this repository they run from the checkout: their scripts set
`UWSN_ROOT` and `UWSN_RUNS` (see `../uwsn_env.sh`), so every path that pointed at the project machine's folders
(`~/uwsn-runs/...`) points at `../runtime/` instead. Set up the checkout once with `./setup.sh` at the repository root.

| File | What it does |
|---|---|
| `demo/run_demo.py`, `demo/run_demo.sh` | the November version's quick demonstration (CCMF v4): simulates fresh networks (seeds 5001–5999, never used by any evaluation), emulates the passive observers, scores the networks with CCMF and the adapted published methods, and only then reveals the ground truth; `--liars`, `--cond` and `--replay` choose the lying model, the attack condition and the replay of earlier networks |
| `demo/cache_ties.json` | the frozen thresholds and tie weights of the comparison across settings; the demonstration and the pipeline use them to count flagged nodes (a score exactly at a threshold counts with its tie weight) |
| `demo/run_pipeline.sh`, `demo/pipeline/` | the whole project in one command: simulates fresh networks from the demonstration seeds, emulates the observers, scores them with CCMF v7 and the six adapted published methods of validation 9 (`pipeline/final_methods.py` calls that validation's frozen code, with its locked calibration and thresholds), and writes the run's results and graphs (the video of the November version on request); options choose the setting, and `--sweep` draws the graphs against one setting |
| `demo/HOW_TO_RUN.md`, `demo/.vscode/tasks.json` | how to run the demonstration and the pipeline from VS Code (seven tasks) or from the terminal |
| `demo/live/` | the live dashboard (VS Code task 0, `live/start_dashboard.sh`): runs and animates networks, and shows the locked validated results, opening with a summary of validation 9 and the paper's figures |
| `simlive/runargs_live.sh` | the simulator wrapper used when the traffic differs from the standard (`--sources`, `--rate`) |
| `demo/make_report_figures.sh` | redraws the data figures of the project report from the locked results, with the scripts that drew them, and compares each with the copy used in the report (project machine only: the stored results and the report are not in this repository) |
| `demo/code_tour.sh` | a guided tour of where each step of the simulation, the observers and CCMF is implemented |
| `video/make_video.py` | the simulation video: `prepare` reads one demonstration network's outputs, `render` draws the frames and `encode` writes the MP4 file |
| `figures/make_figures.py` | figures of validation 4 and of the development of the corroboration step |
| `figures/make_comparison_figures.py` | figures of the comparison across settings, from its result file |
| `figures/make_sens_figure.py` | figure of the sensitivity analysis of CCMF's frozen values, from its result file |
| `figures/make_tie_figure.py` | why the adapted Donegà method flags no node at the strict 5% threshold: on the clean calibration networks 9.1% of honest nodes score exactly its maximum, 1.0, which is therefore also its threshold (`fig_donega_tie.json` holds the figure's numbers) |
| `figures/make_opportunity_sketch.py` | sketch of one forwarding event as a passive observer sees it (an illustration; it reads no data) |
| `figures/palette_check.py` | colour-vision and contrast check of the figure colours |

The demonstration, the pipeline, the dashboard, the video and the code tour run from this repository. The figure
scripts in `figures/` and `video/make_video.py` read stored study results that are not published here.
