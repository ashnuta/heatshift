# Model and experiment design

HeatShift is a synthetic scientific-computing experiment. It asks whether moving
flexible compute work to cleaner electricity can increase thermal exposure when
the low-carbon window coincides with cooling stress. It does not model a real
facility or introduce a new optimal scheduling algorithm.

## Effective thermal model

A 12 m × 8 m rectangle contains 24 identical rack footprints. The scalar field
T(x,y,t) represents an effective local temperature, not a resolved air or chip
temperature. Heat transport is represented by effective diffusion/mixing:

$$
\frac{\partial T}{\partial t}
=\alpha\nabla^2T+\frac{q(x,y,t)}{C_A}
-\frac{h\,c(x,y,t)}{C_A}\left[T-T_s(t)\right].
$$

| Parameter | Default | Meaning |
|---|---:|---|
| Room dimensions | 12 × 8 m | Fixed physical domain |
| Grid | 48 × 32 | Cell-centered temperature field |
| Initial temperature | 22 °C | Uniform initial state |
| Effective diffusivity α | 0.008 m²/s | Simplified mixing; no velocity/pressure field |
| Areal thermal capacity C_A | 20,000 J/(m²·K) | Lumped air/equipment thermal inertia |
| Cooling conductance h | 100 W/(m²·K) | Before spatial/temporal reduction c |
| Normal cooling reservoir T_s | 22 °C | Effective thermal reservoir |
| Rack idle power | 350 W | Always present for all 24 racks |
| Occupied rack increment | 1,600 W | Same increment for every job |
| Thermal analysis threshold | 32 °C | Chosen experiment threshold, not an equipment safety standard |
| Scheduling interval | 300 s | Jobs start/finish only on these boundaries |
| Default thermal step | 1 s | Independent of scheduling interval |
| Simulation horizon | 12 h | 144 scheduling intervals |

Six rack columns and four rows have centers (1+2c, 1+2r) m. An intended
0.8 m square footprint selects cells by their center coordinates. Power is
distributed uniformly over the selected cells and normalized by their total
area: the integrated source always equals the rack's electrical power.
The finite grid approximates the physical footprint; changing resolution can
change its represented shape. Parameters are illustrative, not fitted to measured
data or drawn from the papers cited in the README.

The stencil uses the standard centered five-point Laplacian, forward Euler in
time, and insulated (zero normal flux) walls. Boundary ghost values equal the
adjacent cell-center value. The sufficient nonnegative-coefficient bound is:

$$
\Delta t\leq\left[2\alpha(\Delta x^{-2}+\Delta y^{-2})+
\frac{h\max c}{C_A}\right]^{-1}.
$$

An unstable requested timestep is rejected. Each 300 s slot is divided into
20 diagnostic chunks; each chunk uses enough substeps to stay at or below the
requested timestep. The default uses exactly 1 s steps. Cooling and threshold
diagnostics are sampled every 15 s. Peak temperatures in outputs are sampled
maxima, rather than a guarantee about every intermediate substep.

## Fixed synthetic inputs

For slot index s, elapsed hours at the midpoint are u=(s+0.5)/12.

Carbon intensity, in g CO₂/kWh, is:

$$
I(u)=360-190e^{-\frac12((u-6)/1.35)^2}
+50e^{-\frac12((u-10.5)/1)^2}.
$$

This entire trace is known to the carbon schedulers. That is an idealized
perfect forecast. No measured grid data or forecasting model is used.

| Scenario | Thermal change |
|---|---|
| Normal | T_s=22 °C and c=1 everywhere |
| Heatwave | T_s=22+7 exp[-0.5((u−6)/1.5)²]; c=1−0.035(T_s−22) |
| Cooling failure | c=0.20 in the left third of the room during hours [4,8); otherwise 1 |

The heatwave deliberately overlaps the low-carbon valley. This is a stress test
of that interaction, not evidence that all electricity grids have this timing.
The cooling coefficient never depends on which policy is being evaluated.

Each seed creates 420 jobs with a `std::mt19937` engine. Releases are integer
slots 0–96, durations 2–5 slots, and deadlines 18–36 slots after release, capped
at 144. Integer engine outputs are reduced by modulo to give a deterministic
generator without implementation-specific distribution classes. This simple
generator is suitable for a controlled experiment, not a production workload
distribution. The same seed supplies identical jobs to all nine cases.

## Scheduling rules

Jobs use one rack, cannot migrate or be preempted, and consume their specified
number of full slots. At every scheduling boundary, finished jobs release racks;
pending jobs are considered in earliest-deadline order, breaking ties by job ID.

| Policy | When to start | Where to start |
|---|---|---|
| Immediate | Whenever a rack is free | First free rack in round-robin order |
| Carbon aware | Current intensity is within 15 g/kWh of the best value between now and the job's latest start, or the latest start has arrived | Same round-robin rule |
| Carbon + thermal | Same carbon rule, plus a soft guard: the selected rack must be below 31 °C, unless the latest start has arrived | Free rack with lowest score T_rack + 2(1/c_rack−1) |

T_rack is the maximum temperature over its cells; c_rack is their average
cooling factor. The placement score penalizes degraded cooling. Its coefficient
is a fixed illustrative heuristic, not an optimized/calibrated value. Round-robin
order breaks placement ties. A job whose latest start has arrived overrides
deferral and the soft thermal guard, but still needs a free rack.

These greedy, nonpreemptive heuristics do **not** guarantee deadline feasibility
or the 32 °C bound. Late and unfinished jobs are reported. The baseline uses
round-robin placement rather than repeatedly filling one favored rack.

## Energy, emissions, and fairness

IT energy integrates rack idle power plus the active-job increment. All rack
electricity is assumed to become modeled heat. Electrical cooling power is
positive extracted thermal power divided by the illustrative coefficient of
performance COP=3.5−0.12(T_s−22). The effective reservoir can warm the room
during a heatwave; that environmental heat exchange is not counted as electrical
heating. No pump, lighting, UPS, embodied-carbon, or water model is included.

For each slot:

$$
E_{IT}=P_{IT}\Delta t,\qquad
E_{cool}=\int\frac{\max(0,\sum_i h c_i(T_i-T_s)A_i)}{COP}\,dt,
\qquad M=\sum_s(E_{IT,s}+E_{cool,s})I_s/1000.
$$

Energy is converted to kWh; M is kg CO₂. Cooling uses a trapezoidal diagnostic
integral. The horizon is finite and no terminal thermal-energy adjustment is
made. Thus timing and residual stored heat can affect cooling energy. Most
experiments have an idle tail after job completion, but no exact end-state
equality is assumed.

Exposure is the approximate integral of the floor area above 32 °C, in m²·h.
It captures both the spatial extent and duration of elevated temperature; it is
not a count of overheating servers. Mean start delay uses jobs that started.
`completed` counts finish time ≤144; `on_time` additionally requires finishing
by the job deadline. Missed deadlines include jobs never started or completed
after their deadline. `work_kwh` integrates active-job power separately from idle
and cooling, making omitted work visible.

In the checked-in ten-seed study every job finishes under every policy and each
seed has exactly equal IT/work energy across policies. Three jobs finish late
for seed 8 in the heatwave under the combined policy. Savings are never inferred
from dropped work. A lower thermal exposure is not presented as a hard safety
guarantee.

## Parallel implementation

OpenMP assigns grid rows with static work sharing. Each thread writes a unique
output cell while reading the previous field. A barrier finishes updates before
a single thread swaps buffers; the single construct's implicit barrier makes the
new buffers visible before the next substep. Scheduling and diagnostic sums use
a fixed serial order, so thread count does not change decision inputs.

MPI uses cyclic distribution of independent `(seed, scenario, policy)` cases.
Task k belongs to rank k mod P. Each rank has separate state and unique output
directories. A reduction combines disjoint result slots, and maximum rank wall
time is reported. This is a parameter sweep, **not** MPI domain decomposition of
one grid. All MPI calls occur on the main thread with `MPI_THREAD_FUNNELED`.

## Validation and limits

The C++ tests compare cooling to an analytic exponential solution, check first
order temporal convergence, compare diffusion to an insulated cosine mode and
check second order spatial convergence, test conservation with no cooling,
check source energy, enforce the diffusion maximum principle, reject unstable
steps, and compare serial/OpenMP fields exactly. These tests verify the
discretized solver, not the physical calibration of the full data-center model.

Integration tests inspect exported job ledgers independently: identical workloads,
no overlapping rack reservations, release/duration constraints, completed-work
energy, actual late-job counts, emissions accounting, standalone serial/OpenMP
equality, and MPI result coverage/equality with uneven task distributions.

The timestep sensitivity study halves Δt for all 90 cases. The complete control
loop can change decisions when tiny numerical differences cross the 31 °C
dispatch threshold; its sensitivity is reported separately from the analytic
solver convergence checks. A room-scale spatial convergence study, real
measurements, realistic flow/cooling controls, uncertain forecasts, and different
timing correlations remain future work. Do not interpret modeled reductions as
validated real-world savings.
