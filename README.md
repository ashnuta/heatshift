# HeatShift

### Parallel simulation of carbon-aware data-center scheduling under cooling stress

**A study of emissions, thermal exposure, and job completion under cooling stress.**

HeatShift compares immediate execution, carbon-aware scheduling, and scheduling
that also considers temperature. A two-dimensional thermal simulator tests normal
cooling, a heatwave, and a partial cooling failure with identical workloads.

**CSCI 596 final project · Ashnuta · USC · C++17 / OpenMP / MPI / Python**

![Three scheduling policies during a synthetic partial cooling failure](assets/heatshift.gif)

## Main result

In a controlled ten-seed experiment, carbon-only scheduling concentrates work in
cleaner hours and increases thermal exposure during cooling stress. Under a
partial cooling failure, adding temperature awareness reduces mean exposure
above 32 °C by **55.4% relative to carbon-only scheduling**, while retaining an
estimated **4.0% emissions reduction relative to immediate execution**.

Every policy finishes all 420 jobs in every workload. In the heatwave, the
combined policy has **3 late jobs out of 4,200**, and gives up almost all of the
carbon-only emissions benefit. The heuristic manages a tradeoff; it does not
guarantee deadlines or a temperature ceiling.

These are **synthetic experiments with an illustrative thermal model**, not
measured facility savings. The heatwave intentionally coincides with cleaner
electricity. The contribution is a reproducible stress comparison, not a claim
that carbon-aware or temperature-aware scheduling is new.

![Mean emissions, thermal exposure, and peak temperature over ten workload seeds](assets/overview.png)

## Reproduce the experiment

Linux, WSL, or an HPC CPU node needs a C++17 compiler, GNU Make, and OpenMP.
MPI additionally needs an MPI C++ compiler wrapper. Python is used only for
tests, plotting, and benchmark orchestration.

```bash
make all
make mpi
make test

# One illustrative workload with traces and temperature frames (nine cases).
./build/heatshift --threads 1 --out results/run

# Ten-workload comparison (90 cases, no large frame files).
./build/heatshift --threads 1 --seed 7 --seed-count 10 --no-traces --out results/study

python3 -m pip install -r requirements.txt
python3 scripts/plot_results.py --input results/run --study results/study
```

For an actual hybrid run:

```bash
mpirun --bind-to none -n 4 ./build/heatshift_mpi --threads 2 \
    --seed 7 --seed-count 10 --out results/run-hybrid
```

Allocate at least eight CPU cores for that command. On shared clusters submit
the provided batch script, rather than running a sweep on the login node.
See [Discovery instructions](docs/DISCOVERY.md). No GPU is required.

## Methods

| Component | Implementation |
|---|---|
| Thermal model | Effective 2D heat diffusion, rack heat sources, spatial cooling sinks |
| Numerical scheme | Cell-centered five-point stencil; explicit Euler; insulated walls |
| Serial baseline | Standalone C++ build with OpenMP disabled |
| OpenMP | Independent grid-row updates; two buffers and synchronized swaps |
| MPI | Independent seed/scenario/policy cases distributed cyclically to ranks |
| Scheduling | Greedy nonpreemptive heuristics with release times and deadlines |
| Accounting | Identical job work; IT plus modeled cooling electricity; explicit late/unfinished counts |
| Visualization | Temperature animation, heatmaps, time series, comparison charts |

The normal-case thermal guard stays inactive and the symmetric rack layout yields
equivalent carbon-only and combined results. This is an expected control case.
The [model specification](docs/MODEL.md) defines equations, units, parameters,
workload generation, scheduling rules, numerical stability, and limitations.

## Results

Means over ten synthetic workloads, seeds 7–16. Peak is the mean of each run's
sampled maximum; on-time totals are aggregated across the 4,200 jobs per row.
All 4,200 jobs finish in every row. All policies have equal IT energy per seed.

| Scenario | Policy | Emissions (kg CO₂) | Peak (°C) | Exposure above 32 °C (m²·h) | On time |
|---|---|---:|---:|---:|---:|
| Normal | Immediate | 112.88 | 27.78 | 0.00 | 4200/4200 |
| Normal | Carbon aware | 106.06 | 27.79 | 0.00 | 4200/4200 |
| Normal | Carbon + thermal | 106.06 | 27.79 | 0.00 | 4200/4200 |
| Heatwave | Immediate | 115.10 | 36.12 | 169.90 | 4200/4200 |
| Heatwave | Carbon aware | 108.76 | 36.38 | 240.63 | 4200/4200 |
| Heatwave | Carbon + thermal | 115.00 | 35.97 | 163.18 | 4197/4200 |
| Cooling failure | Immediate | 112.89 | 39.51 | 76.02 | 4200/4200 |
| Cooling failure | Carbon aware | 106.09 | 40.64 | 106.69 | 4200/4200 |
| Cooling failure | Carbon + thermal | 108.34 | 38.51 | 47.54 | 4200/4200 |

![The synthetic heatwave, workload shifting, and temperature over time](assets/heatwave_timeline.png)

Raw data: [ten-seed summary](results/study/summary.csv),
[run configuration](results/study/run.json), and
[illustrative single-seed outputs](results/local).
Figures are generated from these CSV files by `scripts/plot_results.py`.

## Validation and parallel performance

`make test` runs analytic cooling/diffusion and convergence checks, heat
conservation, source-energy balance, stability rejection, job-ledger and
emissions accounting checks, and serial/OpenMP equality. With `make mpi` built,
it also verifies MPI task coverage and equality at two/four ranks with two
threads per rank. See [validation evidence](docs/VALIDATION.md).

### USC Discovery run

The hybrid program completed on USC Discovery on December 2, 2026:

| Item | Verified result |
|---|---|
| Slurm job | 15267789 |
| Partition | main (CPU) |
| Allocation | 1 node, 4 MPI processes, 2 OpenMP threads per process |
| Job state / exit code | COMPLETED / 0:0 |
| Experiments | 90 |
| Simulation sweep runtime | 138.925 seconds, including result output |
| Total batch elapsed time | 2 minutes 29 seconds, including compilation |
| Job completion | All 420 jobs completed in every case |
| Missed deadlines | 3 across the 90 cases |

This confirms cluster execution. It is a single hybrid run, not a measurement
of cluster speedup. The following scaling measurements were collected locally.

The [local performance measurements](docs/PERFORMANCE.md) are development-host
measurements, not Discovery results. OpenMP kernel speedup and MPI scenario-sweep
speedup are measured separately. The script records three randomized repeats,
raw times, medians, efficiency, grid size, and environment:

```bash
python3 scripts/benchmark.py --mpi --repeats 3
```

The small physical simulation grid is not the OpenMP performance benchmark.
The latter uses a fixed larger grid and a fixed update count, so it measures
the stencil's strong scaling without scheduler/plotting overhead.

## Repository guide

- `src/thermal.hpp`: numerical solver and OpenMP stencil.
- `src/simulation.hpp`: synthetic inputs, scheduling, and energy accounting.
- `src/main.cpp`: CLI, MPI experiment distribution, output, and kernel timing.
- `tests/`: analytic tests and independent exported-ledger checks.
- `scripts/`: plotting, benchmarks, and Discovery batch jobs.
- `results/`: checked-in numerical results and raw measurements.
- `docs/`: model, validation, performance, Discovery steps, and presentation notes.

## Prior work and scope

- Radovanovic et al., [Carbon-Aware Computing for Datacenters](https://arxiv.org/abs/2106.11750),
  2021. Establishes carbon-aware time shifting; HeatShift uses a deliberately
  simple threshold heuristic rather than reproducing Google's optimization.
- Moore et al., [Making Scheduling “Cool”: Temperature-Aware Workload Placement
  in Data Centers](https://www.usenix.org/legacy/events/usenix05/tech/general/full_papers/moore/moore_html/),
  USENIX 2005. Establishes the role of temperature-aware placement; HeatShift
  does not reproduce its thermodynamic model or claim its measured savings.
- [OpenMP parallel construct](https://www.openmp.org/spec-html/5.2/openmpse57.html)
  and [MPI thread initialization](https://docs.open-mpi.org/en/v5.0.x/man-openmpi/man3/MPI_Init_thread.3.html)
  document the parallel programming mechanisms used here.

The model lacks resolved airflow, hardware calibration, realistic demand and
grid traces, uncertain forecasts, water use, and embodied emissions. The 32 °C
threshold and policy weights are experimental choices. Future work should test
different heat/carbon timing correlations, grid resolution, and better deadline
admission policies before drawing operational conclusions.

Presentation notes: [one-minute walkthrough](docs/PRESENTATION.md).
