# Live demo: how to run it

> **17 Dec 2026:** the live dashboard (task UASN 0) and the pipeline (tasks 1-3) now show **CCMF v7, the final method
> of the paper**, against the six adapted methods of validation 9 (see HOW_TO_RUN.md, "What changed on 17 Dec").
> This guide was written for the November review: its `run_demo.sh` numbers and the simulation video describe
> CCMF v4. The comparison graphs below are the paper's Fig. 4 (comparison across settings, CCMF v4) and remain valid.

> 14 Nov 2026: the one-command pipeline (simulation, results, graphs and video for any setting, also as VS Code tasks) is
> described in HOW_TO_RUN.md. The demo now counts nodes tied at a threshold with the frozen tie weight, so Donega's
> caught / false alarms are expected counts instead of 0 / 0 (HOW_TO_RUN.md, section 7), and the map draws every node
> at its own position (it was shifted by one node number before).

Open a WSL terminal and run, from this folder:

    cd analysis/tools/demo          # from the repository root (set up once with ./setup.sh)

Each run simulates 12 fresh networks (about 30 seconds) and then scores them. It ends with the validated result for
the same setting.

## Before the review (once)

    ./run_demo.sh --prepare           # recomputes the frozen calibration values (already included in the repository)
    ./run_demo.sh --liars worst       # a rehearsal run; it also leaves networks you can replay

## Suggested order in front of the panel (about 3 minutes)

1. `./run_demo.sh`: standard attack, truthful observers.
   - Point at "droppers caught": at the same false-alarm budget (about 5%), CCMF catches most droppers, while the
     adapted published methods catch few.
   - Say that on a dozen networks the AUC differences between the methods (about 0.01 here) are noise, and point at the
     validated result at the bottom (400 networks).
2. `./run_demo.sh --liars worst`: insiders lie about everyone.
   - The published methods lose accuracy; CCMF stays high, because its consistency filter sets the liars aside.
3. Optional:
   - `./run_demo.sh --liars vouch`: colluding insiders vouch for each other, which the packet-majority rule handles;
   - `./run_demo.sh --cond NOISE_S75`: the noisy channel.
4. Open the network map that the run prints (the PNG path). In Windows File Explorer, type `\\wsl.localhost\Ubuntu-22.04`
   in the address bar and follow the path.
   - Blue: flagged by CCMF. Ringed: true droppers, revealed only after scoring.

## If something goes wrong
- No time to simulate: replay networks simulated earlier, which is instant and gives identical results:
  `./run_demo.sh --replay --seed 5008 --liars worst`
- "seed was already simulated": a fresh run picks new seeds automatically; for old seeds add `--replay`.

## What the demo does and does not use
- The observers' records come from what each node overheard: decoded packets and its own receiver state.
- Ground truth (which nodes are insiders and which dropped) is used only after scoring, to print the result.
- The scoring is CCMF exactly as validated, with the frozen calibration values.
- Demo seeds are 5001-5999, outside every evaluation of the project.

## Simulation video (play it before the live demo)
- File: the review's copy was `final_review_2026-11-10/video/simulation_video.mp4` on the project machine (about
  3.5 minutes, 1920 x 1080, no sound; talk over it). From this repository, every pipeline run writes its own video
  (`results/<run>/simulation_video.mp4`); copy it to the Windows desktop so that it plays smoothly.
- Everything in it is read from one simulated network's own logs (demonstration seed 5008): real positions, real
  routes, the real drop and the real collision.
- What to say, scene by scene:
  1. **Network:** 100 nodes drift with the current; 20 of them are hidden insiders.
  2. **HH-VBF:** one real packet, hop by hop inside the 400 m pipe; the best-placed candidate forwards first.
  3. **Attack:** insider 8 is the only node in the pipe; it receives the packet and never forwards it.
  4. **Ambiguity:** an honest forward is lost in a collision, so the observer sees the same silence; its own receiver
     knows the channel was busy.
  5. **Observers:** they only listen and count forwards heard, silences on a clear channel and silences on a busy one.
  6. **CCMF:** clear-channel evidence, median over observers, consistency filter, majority re-check; scores grow.
  7. **Lying insiders:** CCMF sets aside 14 observers, 11 of them insiders.
  8. **Result:** CCMF caught 4 of the 7 droppers with no false alarm, and the same 4 when the insiders lied.
  9. **Comparison:** the graphs below; then the validated results.

## Comparison graphs (for "how does it compare with other papers?")
Figure: `final_review_2026-11-10/figures/comparison/fig_cmp_panels.png` (1,200 new networks, 100 per point).
- The methods compared solve the same problem as ours, identifying nodes that fail to forward from overheard traffic:
  Signori et al. 2022, Donega et al. 2026 and the classic watchdog (Marti et al. 2000).
- (a) More malicious nodes: CCMF catches about 71% of the droppers at every level, against about 51% for the best
  other method.
- (b) Faster nodes: CCMF's false alarms fall (6.9% to 3.4%), while Donega's (to 9.4%) and the watchdog's (to 8.3%) rise.
- (e) Lying insiders: CCMF loses little (0.925 to 0.894), while the others fall to 0.82 or less.
- Be ready for these points:
  - At 1.2 m/s the watchdog detects more (56% against 44%), but with 8.3% false alarms against CCMF's 3.4%.
  - At drop probability 0.5, Donega is level with CCMF.
  - At drop probability 1.0, every method fails: a node that drops everything never transmits, so no passive observer
    ever learns where it is (only 35 of 469 such droppers were ever visible). That is a black hole, not selective
    forwarding; it needs a sink-side check.
- "Why not compare with EAQTE?" (if the panel remembers it from your earlier literature survey) EAQTE evaluates the
  general trust of neighbours from energy, data and communication evidence; our observers only listen, so they have none
  of the first two. We implemented its environment gate early in the project and found that it never activates in our
  network (its score never falls below 0.354, against a cut-off of 0.3). We used its evaluation style for our graphs.
- "Which published work is closest to yours?" Donega et al. 2026 (IEEE Transactions on Communications). Its nodes
  overhear whether their neighbours forward, combine their own opinions with other nodes' recommendations, and are
  tested against packet dropping and false recommendations (slandering), with a sea trial. The differences: it uses
  flooding, not HH-VBF; it estimates the channel state from a model, while CCMF uses the observer's own receiver; and it
  weights recommendations by reputation, while CCMF takes medians and adds two checks against lying and colluding
  observers. In our graphs it is the strongest other method in 8 of 12 settings.
- "How did you choose CCMF's values, and do they matter?" Every value was fixed before the validation that first used it,
  mostly from 10 calibration networks without any attack, and never changed afterwards. A sensitivity analysis, planned and
  frozen in advance, then changed each value in turn (19 other values in all) and scored again the 1,670 validation networks:
  - with any tested shrinkage, consistency cut-off, channel-state window or corroboration minimum, CCMF stayed ahead of the
    best published method in all 22 combinations;
  - only coarser strata (6, 3 or 1 instead of 18) cost it one combination, truthful observers in the standard condition,
    by 0.001, where its margin was already the smallest (+0.009); they also lowered its AUC by about 0.011 on average, so
    the strata are a working part of the method;
  - windows longer than 8 s change nothing: collisions at an observer happen within about 6 s of the forward or more than
    16 s later.
  It re-used the validation networks, so it shows robustness rather than a new confirmation.
