# Demonstration, video and figure tools

Copied as run, with absolute home paths replaced by `~/...` (hashes in
[`../studies/ORIGINALS.md5`](../studies/ORIGINALS.md5)).

| File | What it does |
|---|---|
| `demo/run_demo.py`, `demo/run_demo.sh` | live demonstration: simulates fresh networks (seeds 5001–5999, never used by any evaluation), emulates the passive observers, scores the networks with CCMF and the adapted published methods, and only then reveals the ground truth; `--liars`, `--cond` and `--replay` choose the lying model, the attack condition and the replay of earlier networks |
| `video/make_video.py` | the simulation video: `prepare` reads one demonstration network's outputs, `render` draws the frames and `encode` writes the MP4 file |
| `figures/make_figures.py` | figures of validation 4 and of the development of the corroboration step |
| `figures/make_comparison_figures.py` | figures of the comparison across settings, from its result file |
| `figures/make_sens_figure.py` | figure of the sensitivity analysis of CCMF's frozen values, from its result file |
| `figures/make_opportunity_sketch.py` | sketch of one forwarding event as a passive observer sees it (an illustration; it reads no data) |
| `figures/palette_check.py` | colour-vision and contrast check of the figure colours |

The tools need the same data layout as the analysis code (`~/uwsn-runs/stageF_dev/...`) and Matplotlib; the video also
needs `imageio-ffmpeg`.
