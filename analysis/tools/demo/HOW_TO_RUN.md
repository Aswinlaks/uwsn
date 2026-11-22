# Running the project from VS Code (G103, external review 16 Nov 2026)

> **In this repository** these files are in `analysis/tools/demo`. They are kept as they were run on the project machine, where the folder is `~/uwsn-runs/stageF_dev/final_review_2026-11-10/demo`, and they need that machine's data layout (see [`../README.md`](../README.md)).

Everything below runs from this folder: `~/uwsn-runs/stageF_dev/final_review_2026-11-10/demo`.

## 1. Open the folder in VS Code

In the Ubuntu (WSL) terminal:

```
cd ~/uwsn-runs/stageF_dev/final_review_2026-11-10/demo
code .
```

## 2. Run from VS Code

**Terminal > Run Task...** lists these tasks. **Ctrl+Shift+B** runs task 1 directly.

| Task | What it does | Time |  
|---|---|---|
| UASN 1 | Full pipeline, standard setting: simulation, results, graphs, video | about 4 min |
| UASN 2 | Full pipeline, with your own setting (VS Code asks for each value; press Enter to keep the default) | depends on the setting |
| UASN 3 | Vary one setting (e.g. nodes = 70,100,140): every graph is drawn against it | about 2.5 min plus the video |
| UASN 4 | Quick demo: 12 networks, table only | about 40 s |
| UASN 5 | Redraw the report's and slides' figures from the stored results and check them against the printed copies | about 20 s |
| UASN 6 | Open the latest results folder in Windows Explorer | instant |
| UASN 7 | Code tour (where each step is implemented) | instant |

When a pipeline task finishes, its results folder opens by itself.

## 3. The same in the terminal

```
./run_pipeline.sh                                  # standard: 100 nodes, 20% insiders, drop probability 0.75, 12 networks
./run_pipeline.sh --nodes 140                      # 140 nodes in the same volume
./run_pipeline.sh --attackers 30 --drop 0.5        # 30% insiders that drop half of their packets
./run_pipeline.sh --speed 0.6                      # faster drift
./run_pipeline.sh --attack adaptive                # insiders drop only while they have fewer neighbours than usual
./run_pipeline.sh --liars worst                    # insiders also lie as observers (worst | camo | vouch)
./run_pipeline.sh --sweep nodes=70,100,140         # graphs against the number of nodes
./run_pipeline.sh --sweep attackers=10,20,30,40    # graphs against the share of insiders
./run_pipeline.sh --video full                     # 1920x1080 video (about 7 min); default is quick (1280x720, about 3 min)
./run_pipeline.sh --video none                     # results and graphs only (about 1 min)
./run_pipeline.sh --help                           # every option
```

## 4. What a run writes (results/<date>_<time>_<setting>/)

- `summary.txt`: the results table.
- `results.json`: every number, the seeds and the exact simulator command of each network.
- `figures/fig_overview.png`: four panels:
  - (a) droppers caught;
  - (b) honest nodes flagged, with the 5% target dashed;
  - (c) AUC with its 95% interval;
  - (d) ROC curve.
- `figures/fig_detection.png`, `fig_auc.png`, `fig_matched.png`, `fig_roc.png`: the same measures as separate graphs.
- `figures/fig_map.png`: the first network, with the nodes CCMF flagged and the true droppers.
- With `--sweep`, `fig_sweep_panels.png` and four single graphs replace the graphs above. Each shows a measure against the varied setting, in the style of the report's comparison-across-settings figure.
- `simulation_video.mp4`: the first network, rendered from its own logs. Its title shows the setting, and the comparison scene shows this run's own graphs.

Every graph prints its setting, the number of networks and the seeds at the top. A change of parameters therefore shows on every output.

## 5. Reading the terminal

1. `[1/5]`: ns-3 simulates the networks in parallel, one process per network.
2. `[2/5]`: every node, as an observer, turns its own receiver log into records: MATCH (it heard the neighbour forward), SILENT, or OTHER-UP. No ground truth is used.
3. `[3/5]`: CCMF and the adapted published methods score every node from those records, with the frozen values.
4. `[4/5]`: only now are the insiders and the actual droppers read from the simulator, to check the scores.

The table has one row per method:

| Column | Meaning |
|---|---|
| AUC [95% interval] | Chance that a true dropper is ranked above an honest node (1.0 perfect, 0.5 guessing). Pooled over the networks; the interval comes from resampling networks. |
| droppers caught / false alarms | Each method's frozen threshold, set on clean networks so that 5% of honest nodes are flagged. |
| caught at 5% f.a. | Each method's ROC curve read at exactly 5% false alarms, so every method gets the same budget. |

Then:
- the 10 most suspicious nodes of the first network, with the truth for each;
- the locked validated result, when the setting is one that was validated.

## 6. What to say when the panel changes a setting

- **"Only 12 networks?"** With 12 networks the intervals are wide, and AUC differences of about 0.01 are noise. The validated results used 870 + 800 networks, and the comparison across settings used 100 networks per point. A live run shows that the chain works for any setting and that the trend matches.
- **"Why are false alarms not 5% in this setting?"** The thresholds are frozen: they were set once, on clean 100-node networks at 0.3 m/s. In other settings the false-alarm rate drifts, which the report's comparison-across-settings figure also shows. Use the "caught at 5% f.a." column for a fair comparison at the same budget.
- **Settings fixed in the scenario:**
  - the 3 km x 3 km x 2.5 km volume;
  - the 1 km acoustic range and the 400 m pipe radius;
  - 10 sources, each sending one packet every 30 s;
  - the 3,000 s run.

  The observers' geometry uses the same range and pipe radius, so changing them means rebuilding the simulator and recalibrating.
- **Drop probability 1.0:** every method fails, with AUC near 0.07. An insider that never forwards is never seen as a relay, so no observer has an opportunity to judge it: a black hole needs another detector, for example at the sink. The report says this.

## 7. Donega's numbers ("why is it 0?", or "why 7.2 of 57?")

- **What the score is.** The adapted Donega score is the reputation-weighted share of a node's judges that distrust it, so it can never exceed 1.0.
- **The tie at 1.0.** On the 10 clean calibration networks (no attackers), 23 of 254 honest nodes (9.1%) score exactly 1.0. They were silent in 85% of the opportunities recorded about them, where 41% would be expected.
- **Why the strict rule flags nobody.** The 5% threshold is therefore 1.0 itself, and no score can lie above it. That rule ("score above the threshold", used in validations 4 and 5) flags nobody: 0 caught and 0 false alarms. Any lower threshold flags all 9.1% at once.
- **The standard remedy.** Flag each tied node with probability 0.05 / 0.091 = 0.552. This reads the ROC curve with ties as straight segments, the same way AUC counts ties as half. That is why the demo shows "7.2 of 57": it is an expected count.
- **The fair comparison.** The comparison across settings used this rule for every method. In the standard setting, Donega catches 51.3% at 5.1% false alarms; CCMF catches 71.1% at 5.6%.
- **AUC is unaffected,** so the AUC comparison stands as reported.
- **Where to show it:**
  - slides 14 and 17: the footnote under the results table and the note under the live-run table;
  - in the report, Figure 4 and the paragraph under it;
  - in a pipeline run, the straight green line at the start of the ROC graph, which is that tie.

## 8. Before the review

- Keep at least 15 GB free on C:. A network takes about 85 MB while it runs; afterwards all but the first network of each setting are gzipped.
- **Fallbacks if something fails live:**
  - `./run_pipeline.sh --again results/<a folder>` redoes a stored run without simulating;
  - `./run_demo.sh --replay --seed 5032 --liars worst` reproduces the report's demo figure in about 7 s.
- Rehearsed runs (14 Nov) are in `results/`: the standard setting with its video, 140 nodes, and the sweep over 70, 100 and 140 nodes.
