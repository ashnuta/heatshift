# Run on USC Discovery

This is a CPU project. It uses MPI to distribute experiments and OpenMP inside
each thermal solver. A GPU allocation is unnecessary.

## 1. Upload the project

From Windows PowerShell, after extracting the project ZIP into your course folder:

```powershell
cd "C:\Users\ashnu\Desktop\Ashnuta USC\CSCI 596"
scp -r .\heatshift ashnutau@discovery.usc.edu:/scratch1/ashnutau/cs596/
```

Use your usual working Discovery SSH hostname if it differs. This command assumes
the parent `/scratch1/ashnutau/cs596` directory already exists, as it did for HW6.
The remote project directory should contain `Makefile`, `src`, and `scripts`.

## 2. Build and submit from the Discovery terminal

```bash
cd /scratch1/ashnutau/cs596/heatshift
module load gcc/13.3.0 openmpi/5.0.5
make all mpi
./build/test_thermal
sbatch scripts/discovery.sl
```

The script retains the course account `anakano_429` used in earlier homework.
It requests one node, four MPI ranks, and two OpenMP threads per rank: eight CPU
cores in total. No partition is hardcoded, so Discovery chooses the account's
default CPU partition. If a partition is required by your account, use the
actual allowed CPU partition rather than adding `gpu`.

## 3. Inspect the result

```bash
squeue -u ashnutau
```

Use the actual submitted job ID in the following commands, replacing `JOBID`:

```bash
sacct -j JOBID --format=JobID,State,ExitCode,Elapsed
cat heatshift-JOBID.out
cat results/discovery-JOBID/run.json
cat results/discovery-JOBID/summary.csv
```

Successful completion should produce 90 cases. Check `COMPLETED`, exit code 0:0,
all 420 jobs completed per case, and inspect late-job counts. Do not resubmit a
pending job just because it has not started; queue time is not program runtime.
The local checked-in results do not establish that a Discovery job has run.

## 4. Measure parallel performance

```bash
sbatch scripts/benchmark.sl
```

This performs three randomized repeats of OpenMP 1/2/4-thread thermal-kernel
timings and MPI 1/2/4-rank full sweeps. MPI benchmarks use one thread per rank
to measure MPI separately. The main simulation job above exercises the hybrid
4-rank ×2-thread program. Timing setup, grid size, affinity, raw repeats, speedup,
and efficiency are recorded. Do not compare different grids as strong scaling.

## 5. Download outputs

In Windows PowerShell, replace the job IDs with the real ones:

```powershell
cd "C:\Users\ashnu\Desktop\Ashnuta USC\CSCI 596\heatshift"
scp -r ashnutau@discovery.usc.edu:/scratch1/ashnutau/cs596/heatshift/results/discovery-JOBID .\results\
scp -r ashnutau@discovery.usc.edu:/scratch1/ashnutau/cs596/heatshift/results/bench-discovery-JOBID .\results\
```

Plotting needs Python, NumPy, Matplotlib, and Pillow. The C++ simulation and
benchmarks do not need these plotting packages. You can plot on your laptop:

```powershell
py -m pip install -r requirements.txt
py scripts/plot_results.py --input results/discovery-JOBID --study results/discovery-JOBID
```

After verifying outputs, add the Discovery summary, run metadata, scaling CSV,
raw timing CSV, and updated figures to GitHub. Result folders are ignored by
default to avoid accidentally committing every cluster run; use `git add -f`
for the specific final files you decide to publish.
