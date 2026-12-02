#!/usr/bin/env python3
"""Repeated strong-scaling measurements; records actual times and environment.

OMP: thermal stencil only, fixed grid and update count, timed inside C++.
MPI: fixed collection of 27 full simulations, no traces; barrier/reduction timing.
MPI process startup, plotting, and compilation are excluded from reported times.
"""
import argparse
import csv
import json
import os
from pathlib import Path
import platform
import random
import shutil
import statistics
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', type=Path, default=Path('results/benchmarks'))
    ap.add_argument('--repeats', type=int, default=3)
    ap.add_argument('--threads', type=int, nargs='+', default=[1,2,4])
    ap.add_argument('--ranks', type=int, nargs='+', default=[1,2,4])
    ap.add_argument('--nx', type=int, default=768)
    ap.add_argument('--ny', type=int, default=512)
    ap.add_argument('--steps', type=int, default=600)
    ap.add_argument('--mpi', action='store_true')
    ap.add_argument('--no-affinity', action='store_true', help='disable binding in a container without CPU topology information')
    args = ap.parse_args()
    if args.repeats<1 or 1 not in args.threads or any(t<1 for t in args.threads):
        ap.error('positive repeats/threads and a one-thread baseline are required')
    if args.mpi and (not shutil.which('mpirun') or not (ROOT/'build/heatshift_mpi').exists() or 1 not in args.ranks):
        ap.error('MPI mode needs mpirun, make mpi, and a one-rank baseline')
    args.out.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, OMP_DYNAMIC='FALSE', OMP_PROC_BIND='close', OMP_PLACES='cores')
    if args.no_affinity:
        env['OMP_PROC_BIND']='FALSE'
        env.pop('OMP_PLACES',None)
    # No oversubscription flag: use resources actually allocated by the scheduler.
    configs = [('openmp',t,r) for t in args.threads for r in range(args.repeats)]
    if args.mpi:
        configs += [('mpi',n,r) for n in args.ranks for r in range(args.repeats)]
    random.Random(596).shuffle(configs)
    results=[]
    reference=None
    mpi_reference=None
    for order,(mode,workers,rep) in enumerate(configs):
        directory = args.out/f'{mode}_{workers}_repeat_{rep}'
        if mode=='openmp':
            command=[str(ROOT/'build/heatshift'), '--benchmark', '--nx', str(args.nx),
                '--ny', str(args.ny), '--steps', str(args.steps), '--threads', str(workers), '--out', str(directory)]
            subprocess.run(command, check=True, env=env)
            with (directory/'benchmark.csv').open() as f:
                row=next(csv.DictReader(f))
            seconds=float(row['seconds'])
            if reference is None: reference=float(row['checksum'])
            if abs(float(row['checksum'])-reference)>1e-8:
                raise RuntimeError('OpenMP checksum changed with thread count')
        else:
            command=['mpirun','--bind-to','none','-n',str(workers), str(ROOT/'build/heatshift_mpi'),
                '--threads','1','--seed','7','--seed-count','3','--no-traces','--out',str(directory)]
            # A one-thread rank should not inherit a multi-thread affinity setting.
            mpi_env=dict(env,OMP_PROC_BIND='FALSE')
            subprocess.run(command,check=True,env=mpi_env)
            seconds=json.loads((directory/'run.json').read_text())['wall_seconds']
            with (directory/'summary.csv').open() as f:
                canonical=[{k:v for k,v in row.items() if k!='rank'} for row in csv.DictReader(f)]
            if len(canonical)!=27:
                raise RuntimeError('MPI benchmark did not produce all 27 cases')
            if mpi_reference is None: mpi_reference=canonical
            if canonical!=mpi_reference:
                raise RuntimeError('MPI scientific results changed with rank count')
        results.append({'mode':mode,'workers':workers,'repeat':rep,'order':order,'seconds':seconds})
    with (args.out/'raw.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=['mode','workers','repeat','order','seconds'],lineterminator='\n')
        writer.writeheader(); writer.writerows(results)
    stats=[]
    for mode in ('openmp','mpi'):
        selected=[r for r in results if r['mode']==mode]
        if not selected: continue
        baseline=statistics.median(r['seconds'] for r in selected if r['workers']==1)
        for workers in sorted({r['workers'] for r in selected}):
            times=[r['seconds'] for r in selected if r['workers']==workers]
            median=statistics.median(times)
            stats.append({'mode':mode,'workers':workers,'median_seconds':median,
                'min_seconds':min(times),'max_seconds':max(times),'speedup':baseline/median,
                'efficiency':baseline/median/workers,'repeats':len(times)})
    with (args.out/'scaling.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(stats[0]),lineterminator='\n');writer.writeheader();writer.writerows(stats)
    info={'platform':platform.platform(),'processor':platform.processor(),'python':sys.version,
          'logical_cpus_visible':os.cpu_count(),'affinity_cpus':len(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else None,
          'compiler':subprocess.check_output(['g++','--version'],text=True).splitlines()[0],
          'omp_grid':[args.nx,args.ny], 'omp_steps':args.steps, 'mpi_cases':27,
          'randomized_run_order_seed':596,'threads_per_mpi_rank':1,
          'slurm_job_id':os.environ.get('SLURM_JOB_ID'),
          'slurm_cpus_per_task':os.environ.get('SLURM_CPUS_PER_TASK'),
          'environment':{k:v for k,v in env.items() if k.startswith(('OMP_','OMPI_MCA_','UCX_','HWLOC_'))}}
    (args.out/'environment.json').write_text(json.dumps(info,indent=2)+'\n')
    print(json.dumps(stats,indent=2))


if __name__=='__main__':
    main()
