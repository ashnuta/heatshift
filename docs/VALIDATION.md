# Validation evidence

The checked-in development-host run completed the following checks. These
validate software behavior and numerical consistency, not real-facility accuracy.

## Solver checks

`./build/test_thermal` passes seven groups:

1. Uniform equilibrium remains stationary.
2. Uniform cooling with a source matches an analytic exponential solution;
   halving the timestep halves its leading error.
3. An insulated cosine diffusion mode matches its analytic decay; doubling
   spatial resolution reduces the error by approximately four.
4. Insulated diffusion conserves total heat and does not create new maxima.
5. Four-thread and one-thread fields are exactly equal.
6. A uniform source adds the analytically expected thermal energy.
7. An unstable thermal timestep is rejected.

## End-to-end checks

`python3 tests/test_integration.py` passes six groups. It uses seeds 7 and 8,
all three scenarios and policies, a smaller test grid, and independent checks of
the exported CSV data:

- Standalone serial compilation matches the OpenMP program's summary.
- Thread counts one and two preserve summaries, schedules, and temperature frames.
- Every job is conserved; policies receive the same jobs; release/duration and
  non-overlapping rack reservations hold; completed work and IT energy agree
  with independent sums; reported on-time/missed counts match the actual ledger.
- Emissions equal the independently integrated IT/cooling trace accounting.
- Two/four MPI ranks, each with two threads, cover every task once and match
  serial metrics. Eighteen tasks divided over four ranks tests uneven assignment.
- Invalid timesteps, thread counts, grid sizes, seed counts, and options fail.

MPI tests are skipped if the MPI binary has not been built; `make all mpi`
followed by `make test` enables every group. The local evidence run enabled MPI.
See the captured [test output](../results/validation/test_output.txt).

## Full experiment checks

The ten-seed study contains 90 unique cases. Each has 420 completed jobs, zero
unfinished jobs, and identical per-seed active-work and total IT energy across
all three policies. There are three missed deadlines, all for seed 8 in the
heatwave under the combined policy. The study does not claim every job is on time.

Halving the thermal timestep from 1 s to 0.5 s over all 90 cases changes:

- Estimated emissions by at most 0.114 kg per case.
- Sampled peak temperature by at most 0.521 °C per case.
- Thermal exposure by at most 1.395 m²·h per case.
- No completed-job or missed-deadline counts.

The combined controller branches at a temperature threshold, so a small solver
difference can change job placement/timing. This explains why closed-loop peak
changes are larger than the uniform analytic test error. The study supports
reporting the qualitative tradeoff with rounded quantities, not precision to
many decimal places or exact optimality.

Sensitivity data and per-case differences are retained in
[`results/validation`](../results/validation), with the full half-timestep
summary in [`results/validation-dt-half`](../results/validation-dt-half).
Spatial convergence of the complete rack/control model has not been established;
the spatial test above isolates the diffusion solver.

Reproduce the timestep comparison after generating the reference study:

```bash
./build/heatshift --threads 1 --seed 7 --seed-count 10 --no-traces \
    --dt 0.5 --out results/validation-dt-half
python3 scripts/validate_study.py
```
