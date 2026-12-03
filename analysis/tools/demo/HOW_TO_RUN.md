# Running the project from VS Code (G103; live dashboard added 23 Nov 2026)

Everything below runs from this folder of the repository, `analysis/tools/demo`, after a one-time `./setup.sh` at the
repository root.

## 0. The live dashboard: the whole demonstration inside VS Code

One VS Code tab shows the parameters, the run as it happens, the results, the graphs, an animation of the simulated
network and the locked validated results. Nothing opens outside VS Code.

**Start it**
1. Open this folder in VS Code (section 1).
2. **Terminal > Run Task... > UASN 0: Live dashboard inside VS Code.** The terminal prints `http://localhost:8765`.
3. **Ctrl+click** that link. VS Code opens it in a tab of its built-in Simple Browser. If VS Code asks how to open it,
   choose **Open in simple browser**. Alternatively, press **Ctrl+Shift+P**, run **Simple Browser: Show**, and paste
   the link.
4. Drag the tab wherever you want it, for example beside the code.

**Change a value and run**
- **From the form (left panel):** edit any value and press **Run simulation**. The values are written to
  `live/parameters.ini` and the pipeline starts. The log, the stage list and the progress bar follow the run live.
  When it ends, every tab switches to the new run.
- **From the file:** open `live/parameters.ini` in VS Code, change a value (for example `nodes = 140`), and save with
  **Ctrl+S**. The form shows the new values at once. If **Run automatically when parameters.ini is saved** is ticked,
  the run starts by itself within about 3 s.
- Values that differ from the run on screen are outlined in orange.
- **What can be changed:**

| Group | Values |
|---|---|
| Network | nodes, speed, noise |
| Traffic (packet count) | sources, packet_rate (packets per second per source). The packet count is shown below the form. |
| Attack | attackers (%), drop (drop probability), mode (plain / adaptive), liars (none / worst / camo / vouch) |
| Detection | threshold (CCMF's flag threshold: `frozen` or a number) |
| Run | networks |
| Vary one setting | vary (none, nodes, speed, sources, packet_rate, attackers or drop) and values (2 to 6 values, separated by commas, e.g. `60, 100, 140`) |

- **Vary one setting** (the same as task UASN 3): choose a setting in `vary` and type its values. The run repeats with
  each value on the same networks (seeds); the varied setting's own field is crossed out. Then:
  - **Results** starts with a table of every method's AUC at each value, followed by each value's full table;
  - **Graphs** draws every measure against the varied setting;
  - **Value shown**, a menu that appears above the tabs, chooses whose network is animated and whose scores the threshold
    slider and the top-ten table use. The first value is animated when the run ends; any other value is prepared the
    first time it is chosen (about 15 s).
  - Limits: at most 96 networks in all (for example 3 values x 12 networks, about 2.5 minutes).
- A standard run of 12 networks takes about 1 minute: about 45 s for the pipeline and about 10 s for the animation data.
- A run also adds about 1 GB to `runs/`. The dashboard refuses to start a run if C: would fall below 15 GB free.

**The tabs**
- **Network animation.** The first network of the run, drawn from its own logs, in 3-D:
  - drag to rotate, scroll to zoom, use the time slider and the speed menu;
  - packets travel hop by hop; the rings are acoustic transmissions (1 km range);
  - red crosses are drops by insiders; green marks packets reaching the sink;
  - the glow and blue rings show CCMF's suspicion and its flags, recomputed from the evidence available every
    300 s of simulated time.
  - **Follow a delivered packet** and **Follow a dropped packet** replay one real packet in slow motion. They show:
    - the 400 m pipe from each relay towards the sink;
    - each relay's hold time;
    - the nodes that stand down;
    - the insider that drops the packet.
  - **Show a collision** replays a real case where an honest relay was not heard by an observer because two
    transmissions overlapped. This is why silence alone is not proof.
  - Tick **Observers' records** to see every MATCH or SILENT record as it is made. Tick **Reveal ground truth** to see
    which nodes were insiders.
  - Click a node, or a bar in **Most suspicious nodes now**, to see its counts and score.
- **Results.** The run's table, the same as the terminal shows: AUC with its 95% interval, droppers caught, false
  alarms, and caught at 5% false alarms. Also on this tab:
  - a **threshold slider** for CCMF. It recomputes caught and false alarms from every node's score, moves the point on
    the ROC chart, and the animation's flags follow it. **Save to parameters.ini** keeps the chosen value;
  - the ten most suspicious nodes of network 1, with the truth.
- **Graphs.** The run's own graphs (figures/). Click a graph to enlarge it.
- **Validated results (locked).** The record and report of every study:
  - validations 1-5;
  - the comparison across settings;
  - the sensitivity analysis;
  - Phase III Tiers 1-4.

  They are shown exactly as stored. Each file's md5 is checked against its study's outputs manifest each time the tab
  opens. The paper's and report's figures are below them.

**Runs made outside the dashboard** (tasks 1-3, or `./run_pipeline.sh` in a terminal) also appear in the dashboard
when they finish. Their animation is prepared the first time it is shown, which takes about 10 s.

**Packet count** (`sources`, `packet_rate`) uses the simulator's `--numSources` and `--packetRate` options (wrapper
`../simlive/runargs_live.sh`). In this repository one simulator build carries every option; at the default values it
writes exactly what the validated copy wrote.

Stop the dashboard with Ctrl+C in its terminal. Runs are not affected.

## 1. Open the folder in VS Code

In the Ubuntu (WSL) terminal:

```
cd analysis/tools/demo          # from the repository root
code .
```

## 2. Run from VS Code

**Terminal > Run Task...** lists these tasks. **Ctrl+Shift+B** runs task 1 directly.

| Task | What it does | Time |  
|---|---|---|
| UASN 0 | Live dashboard inside VS Code (section 0) | starts at once |
| UASN 1 | Full pipeline, standard setting: simulation, results, graphs, video | about 4 min |
| UASN 2 | Full pipeline, with your own setting (VS Code asks for each value; press Enter to keep the default) | depends on the setting |
| UASN 3 | Vary one setting (e.g. nodes = 70,100,140): every graph is drawn against it | about 2.5 min plus the video |
| UASN 4 | Quick demo: 12 networks, table only | about 40 s |
| UASN 5 | Redraw the report's and slides' figures from the stored results and check them against the printed copies (project machine only: the stored results and the report are not in this repository) | about 20 s |
| UASN 6 | Open the latest run inside VS Code (summary and graphs) | instant |
| UASN 7 | Code tour (where each step is implemented) | instant |

When a pipeline task finishes, its summary and graphs open inside VS Code (and the live dashboard shows the run).

## 3. The same in the terminal

```
./run_pipeline.sh                                  # standard: 100 nodes, 20% insiders, drop probability 0.75, 12 networks
./run_pipeline.sh --nodes 140                      # 140 nodes in the same volume
./run_pipeline.sh --attackers 30 --drop 0.5        # 30% insiders that drop half of their packets
./run_pipeline.sh --speed 0.6                      # faster drift
./run_pipeline.sh --attack adaptive                # insiders drop only while they have fewer neighbours than usual
./run_pipeline.sh --liars worst                    # insiders also lie as observers (worst | camo | vouch)
./run_pipeline.sh --sources 20 --rate 0.05         # more traffic: 20 sources, one packet every 20 s each (2,880 packets)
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
  - the traffic window (packets from 2 s to 2,900 s; the number of sources and their rate can be changed, see section 0);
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
  - `./run_demo.sh --replay --seed 5032 --liars worst` reproduces the report's demo figure in about 7 s, once those
    networks have been simulated (`./run_demo.sh --seed 5032 --liars worst`, about 40 s).
