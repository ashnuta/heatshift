#!/usr/bin/env python3
"""Validate workload fairness and compare two full-study timestep settings."""
import argparse
import csv
import json
from pathlib import Path


def read(path):
    with Path(path).open() as f:
        return list(csv.DictReader(f))


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--reference',type=Path,default=Path('results/study'))
    ap.add_argument('--alternate',type=Path,default=Path('results/validation-dt-half'))
    ap.add_argument('--out',type=Path,default=Path('results/validation'))
    args=ap.parse_args()
    first=read(args.reference/'summary.csv')
    second=read(args.alternate/'summary.csv')
    key=lambda r:(r['seed'],r['scenario'],r['policy'])
    index={key(r):r for r in second}
    if len(index)!=len(second) or len({key(r) for r in first})!=len(first):
        raise ValueError('duplicate cases')
    if {key(r) for r in first}!=set(index):
        raise ValueError('case sets differ')
    for table in (first,second):
        for r in table:
            if int(r['completed'])!=int(r['jobs']) or int(r['unfinished'])!=0:
                raise ValueError('work incomplete: do not report unqualified carbon savings')
        for seed in {r['seed'] for r in table}:
            group=[r for r in table if r['seed']==seed]
            for metric in ['work_kwh','it_kwh']:
                values=[float(r[metric]) for r in group]
                if max(values)-min(values)>1e-8:
                    raise ValueError('policies executed different amounts of work or IT energy')
    metrics=['carbon_kg','peak_c','hot_area_hours','missed_deadlines']
    differences=[]
    for r in first:
        s=index[key(r)]
        d={k:r[k] for k in ['seed','scenario','policy']}
        d.update({k+'_change':float(s[k])-float(r[k]) for k in metrics})
        differences.append(d)
    args.out.mkdir(parents=True,exist_ok=True)
    with (args.out/'timestep_sensitivity.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(differences[0]),lineterminator='\n')
        writer.writeheader();writer.writerows(differences)
    evidence={'cases':len(first),'all_jobs_completed':True,'identical_work_and_it_energy':True,
        'total_missed_deadlines':sum(int(r['missed_deadlines']) for r in first),
        'dt_halving_max_absolute_change':{k:max(abs(r[k+'_change']) for r in differences) for k in metrics}}
    (args.out/'study_checks.json').write_text(json.dumps(evidence,indent=2)+'\n')
    print(json.dumps(evidence,indent=2))


if __name__=='__main__':
    main()
