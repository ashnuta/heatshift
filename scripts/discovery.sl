#!/bin/bash
#SBATCH --job-name=heatshift
#SBATCH --account=anakano_429
#SBATCH --nodes=1
#SBATCH --ntasks=4
#SBATCH --cpus-per-task=2
#SBATCH --time=00:10:00
#SBATCH --output=heatshift-%j.out

set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?}"
module load gcc/13.3.0 openmpi/5.0.5
export OMP_NUM_THREADS="$SLURM_CPUS_PER_TASK"
export OMP_DYNAMIC=FALSE
export OMP_PROC_BIND=close
export OMP_PLACES=cores

make all mpi
# MPI calls are made by the main thread, outside OpenMP parallel regions.
mpirun --bind-to none -n "$SLURM_NTASKS" ./build/heatshift_mpi \
    --threads "$SLURM_CPUS_PER_TASK" --seed 7 --seed-count 10 \
    --out "results/discovery-${SLURM_JOB_ID}"

# This is a CPU-only job. No GPU partition or GPU allocation is needed.
