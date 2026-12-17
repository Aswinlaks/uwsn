# Run-time files of the demonstration, the pipeline and the dashboard

The analysis code was written on the project machine, where it read its inputs from `~/uwsn-runs/stageF_dev/...`.
This folder holds the part of that tree the tools need, in the same layout, and the run scripts point the code here
(`UWSN_RUNS`, set in `../uwsn_env.sh`).

| Path | Content |
|---|---|
| `stageF_dev/method_dev_2026-10-28/code/` | CCMF and the adapted published methods (`md*.py`, `fv*.py`, `ffig.py`), and the simulator wrappers |
| `stageF_dev/method_dev_2026-10-28/*_FROZEN.json`, `out/calib.json` | the frozen values: thresholds, tie weights, expected silence rates |
| `stageF_dev/method_dev_2026-10-28/out/ext*/E1_E1_12..21` | the 10 clean calibration networks (no attackers), extracted |
| `stageF_dev/method_dev_2026-10-28/val*/`, `figstudy/`, `sens/`, `scen_test/` | locked records, reports and output manifests of the published studies (the dashboard's "Validated results" tab and the video's closing card) |
| `stageF_dev/bpipe_dev/` | the offline observer emulator, and the clean calibration networks' observer tables (`out/O1/`) |
| `stageF_dev/bpeval_dev/scores/O1/` | the calibration networks' saved scores, from which the frozen expectations are recovered |
| `stageF_dev/prospective_validation_2026-10-23/`, `stageF_dev/ca_comparison_2026-10-23/` | the unchanged Study B and Study C code that CCMF imports, with its frozen values |
| `stageF_dev/phase3_tier*/code/` | validation 9's frozen scoring code (CCMF v7, `ft6_val.py`) and the frozen validation 6–8 and Tier 1 modules it imports; the pipeline's `final_methods.py` calls it |
| `stageF_dev/phase3_tier6_2026-11-26/val/out/tier6_results.json` | validation 9's locked results: the pipeline reads each channel's calibration and every method's threshold from it, after checking its MD5 against `MANIFEST_TIER6_OUTPUTS.md5` |
| `stageF_dev/phase3_tier*/` (records, reports, output manifests) | the records and reports of the Phase III studies, shown in the dashboard's "Validated results" tab (exact copies; the study copies are in `analysis/studies/phase3_validations`) |

The files are copies of the originals; only the paths to the project machine's folders were changed. Every run
reproduces the original outputs exactly (checked on the standard setting, a sweep over 60, 100 and 140 nodes, the noisy
channel with adaptive droppers and lying observers, and the quick demo). Files the tools write at run time
(`out/ext/`, `out/ext_dt/`, `out/ext_sp/` beyond the calibration networks) are not tracked.
