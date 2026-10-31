# Scenario extension note (written 2026-10-28, before any scenario run)

DEVELOPMENT-ONLY at this stage. Purpose: test whether the method's advantage survives outside the single simulated
scenario: (1) a noisy channel, where some losses are not collisions; (2) other network densities.

## Simulator copy
simcopy2/ (source copied from the instrumented Study C copy without its build cache, configured fresh with its own
paths), patched as in code/noise_density.patch (49 changed lines):
- AquaSimPhyCmn attributes NoiseMissProb (an arrival is not detected at all: no record, no effect) and NoiseCrcProb (an
  otherwise clean reception fails to decode and is recorded as undecodable, like a CRC failure); both 0 by default;
  their random stream (2,000,000 + node id) is created only when one is above 0. Evaluator-only [NOISEEVAL] lines.
- Scenario option numNodes (default 100) in the same volume; a [SCEN] line only for non-default values.
Requirement before any use: with default options, simcopy2 must reproduce existing runs of the validated copy
(all output files identical; trace compared after masking the known uninitialised header fields, D-16).

## Planned scenarios (levels fixed now)
- NOISE: NoiseMissProb = 0.07 and NoiseCrcProb = 0.07 at every receiver (about 13% of clean receptions lost to noise, half
  of them silently).
- DENSE: numNodes = 140; SPARSE: numNodes = 70 (same volume, same 10 sources, same attacker fraction).
Each with clean (CL03), standard (S75) and stealthy (S30) attacks.

## Seeds
Development check: seeds 451-460 per scenario condition (behaviour checks only: delivery, loss shares, record counts,
and a first look at method ranking). Fresh test: seeds 461 and above, fixed in a separate frozen plan before use.

## Calibration rule (fixed now)
Primary: methods keep their frozen clean E1 calibration (transfer test, no re-tuning). Secondary: re-calibrated on the
scenario's own clean networks (as an operator would during a clean commissioning period).
