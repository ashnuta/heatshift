# One-minute repository walkthrough

Show the GitHub README only. Keep the animation and comparison chart visible.

Suggested script, about 115 words:

> Hi, I'm Ashnuta. My project is HeatShift, a parallel simulation of carbon-aware
> data-center scheduling under cooling stress. I study whether shifting flexible
> work to cleaner electricity can create thermal problems when those hours
> overlap a heatwave or cooling failure. The program compares immediate,
> carbon-aware, and carbon-plus-temperature scheduling using the same workloads.
> A two-dimensional heat solver uses OpenMP, while MPI distributes independent
> experiments. In the synthetic cooling-failure study, adding temperature
> awareness reduced heat exposure by about 55 percent compared with carbon-only
> scheduling, with a smaller emissions benefit. Every job finished; three
> heatwave jobs were late. The repository includes the model, reproducible
> experiments, validation, and visualizations. Next, I'll verify performance on
> Discovery.

Replace the last sentence after the Discovery runs are verified. The 55% figure
is a comparison of mean exposure over ten synthetic seeds, not a claim of
real-world savings. If asked why the normal policies match: the thermal guard
never activates there and the symmetric room gives equivalent placements.

## Likely questions

- **What is parallel?** OpenMP divides stencil grid rows; MPI assigns independent
  seed/scenario/policy experiments to ranks. There is no GPU kernel.
- **Is this CFD?** No. It is an effective diffusion-and-cooling model, suitable
  for this controlled numerical study, without resolved airflow.
- **What is the contribution?** A reproducible stress comparison that tracks
  emissions, thermal exposure, and job service together, rather than claiming a
  new scheduling field or an optimal algorithm.
- **Did you count unfinished work as a saving?** No. All workloads finished and
  per-seed IT energy is identical. Late jobs are explicitly counted.
- **What needs improvement?** Real traces/calibration, forecast uncertainty,
  cooling equipment models, and capacity-aware deadline feasibility.
