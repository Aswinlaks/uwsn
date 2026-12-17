# Analysis code of Studies A, B and C and of CCMF

These folders hold the analysis code of the project's three studies and of its method, CCMF, **copied exactly as it was run**. The only edit
in the copies replaces absolute paths that named the authors' home directory with `~/...` (expanded at run time).
`ORIGINALS.md5` lists, for every file, the hash of the frozen original and the hash of the published copy.

| Folder | Study | What it contains |
|---|---|---|
| `study_a_confirmatory/` | **A** — does HH-VBF eligibility help a single observer? (seeds 41–50) | the opportunity emulator for O1 and B-PIPE (`bpipe_dev/`), the scorer and evaluator (`bpeval_dev/`, `confirm_eval_dev/`), the precheck, label gate and wiring of the staged confirmatory pipeline, the secondary report and the analysis adapter (v3.5) |
| `study_b_prospective/` | **B** — median fusion vs the max-pair rule; coverage dependence (seeds 211–240) | the evaluator `code/pv.py`, the pre-run gate `code/gate_check.py`, the frozen scoring code and models in `frozen/`, and the study's plan, gate record, report and deviations |
| `study_c_channel_aware/` | **C** — comparison with an adapted channel-aware trust model (seeds 241–280) | the evaluator `code/cv.py`, the instrumentation and construct-validity gates (`validate.py`, `gate.py`), the recovery checks, the logging-only physical-layer patch and frozen thresholds in `frozen/`, and the plan, amendments, recovery record and report |
| `ccmf_method/` | **CCMF** — the method, five validations, a scenario test and a comparison across settings (seeds 301–1230 and 1301–1400) | development and evaluation code, frozen values, plans, records, reports and result files (see its [README](ccmf_method/README.md)) |
| `phase3_validations/` | **CCMF v5–v7** — Phase III: validations 6–9 and Tiers 1 and 3 (seeds 1501–4300) | exact copies of the plans, code, simulator changes, freeze and output manifests, records, reports and result files, registered on OSF (see its [README](phase3_validations/README.md)) |

The passive observer itself (`observer.py`, `geom.py`) is in `analysis/stageE/e1/`.

## How the pieces fit

```
simulation runs  →  opportunity tables (bpipe_emulate.py, observer.py)
                 →  pair scores and node rules (bpeval_*, frozen/gen.py, code/cv.py, ccmf_method/code/md*.py)
                 →  one evaluation per study (ce_*, code/pv.py, code/cv.py, ccmf_method/code/fv*.py, fsc.py, ffig.py)
```

Each study froze its plan, code, models and thresholds by MD5 hash before its simulations were run, and its evaluation
was executed exactly once; so was every validation of CCMF. Study C was interrupted by accident and completed under a documented recovery amendment
(`study_c_channel_aware/RECOVERY_RECORD.md`).

## Running the code

- The code expects the authors' data layout: simulation outputs and study folders under `~/uwsn-runs`
  (for example `~/uwsn-runs/stageF_dev/prospective_validation_2026-10-23/sims/<condition>/run_<seed>`), and this
  repository at `~/ns-allinone-3.41/ns-3.41`.
- Raw traces, opportunity tables and ground truth are **not published**, so the evaluations cannot be re-run from this
  repository alone. The simulations can: see [project/REPRODUCING.md](../../project/REPRODUCING.md).
- Python 3.10 with NumPy 1.23.5.

## Results

The results of Studies A–C are summarised in [project/RESULTS.md](../../project/RESULTS.md), those of CCMF v1–v4 in
[ccmf_method/README.md](ccmf_method/README.md) and those of CCMF v5–v7 in [phase3_validations/README.md](phase3_validations/README.md).
