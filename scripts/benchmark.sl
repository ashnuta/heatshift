#!/bin/bash
#SBATCH --job-name=heatshift-bench
#SBATCH --account=anakano_429
#SBATCH --nodes=1
#SBATCH --ntasks=4
#SBATCH --cpus-per-task=2
#SBATCH --time=00:10:00
#SBATCH --output=heatshift-bench-%j.out

set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?}"
module load gcc/13.3.0 openmpi/5.0.5 python/3.11.9
make all mpi
# 8 allocated CPU cores. OMP uses up to 4; MPI uses up to 4 single-thread ranks.
python3 scripts/benchmark.py --mpi --repeats 3 --out "results/bench-discovery-${SLURM_JOB_ID}"
