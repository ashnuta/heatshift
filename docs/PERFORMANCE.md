# Parallel performance

These are **local development-container measurements, not Discovery measurements**.
Three repeats were run in randomized order with a fixed workload per experiment.
OpenMP affinity was disabled because this container does not expose usable CPU topology.
The host is shared, so these timings do not establish hardware peak performance.

| Measurement | Workers | Median (s) | Range (s) | Speedup | Efficiency |
|---|---:|---:|---:|---:|---:|
| openmp | 1 | 0.668 | 0.639–0.790 | 1.00× | 100.0% |
| openmp | 2 | 0.353 | 0.342–0.565 | 1.89× | 94.6% |
| openmp | 4 | 0.231 | 0.204–0.249 | 2.89× | 72.1% |
| mpi | 1 | 5.807 | 5.559–6.120 | 1.00× | 100.0% |
| mpi | 2 | 3.174 | 3.142–3.204 | 1.83× | 91.5% |
| mpi | 4 | 1.667 | 1.635–1.801 | 3.48× | 87.1% |

![Measured local strong scaling](../assets/scaling.png)

## What was timed

- **OpenMP:** one fixed 768 × 512 grid, 600 thermal updates, identical initial conditions and source field. Five warmup updates are excluded. Timing surrounds the stencil advance only; the final checksums match across thread counts.
- **MPI:** one fixed set of 27 full cases (seeds 7–9 × three scenarios × three policies), one thread per rank, no trace/frame output. Timing starts after an MPI barrier and ends after result reduction; maximum rank elapsed time is recorded. MPI initialization, launch, compilation, and plotting are excluded.
- Speedup = median one-worker time / median P-worker time; efficiency = speedup/P. These are separate OpenMP and MPI strong-scaling experiments. Their speedups must not be multiplied to claim a measured hybrid speedup.
- The compiled standalone serial baseline is checked for numerical equality. OpenMP speedup uses the same OpenMP binary at one thread, rather than changing compilers or optimization flags.
- Twenty-seven cases do not divide evenly among four ranks, so some rank imbalance is expected. Synchronization, memory bandwidth, process scheduling, and shared-host activity can also limit scaling.

## Reproduce

```bash
python3 scripts/benchmark.py --mpi --repeats 3
python3 scripts/plot_scaling.py --input results/benchmarks --label "Your measured environment"
```

In a restricted container, use `--no-affinity`. The recorded local run also set `UCX_VFS_ENABLE=n` to avoid an unavailable UCX monitoring socket; this does not change the simulation.

Raw data: [individual repeats](../results/scaling-local/raw.csv), [aggregated scaling](../results/scaling-local/scaling.csv), [environment](../results/scaling-local/environment.json). Per-repeat C++ output and MPI summaries are retained in the same directory. Compiler: GCC 14.2.0; MPI runtime: Open MPI 5.0.7.

For course-cluster results, submit `scripts/benchmark.sl` on Discovery, check job completion and outputs, and then add a separately labeled Discovery section. No Discovery timings are claimed in this version.
