#!/usr/bin/env python3
import argparse
import csv
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--input',type=Path,default=Path('results/scaling-local'))
    ap.add_argument('--output',type=Path,default=Path('assets/scaling.png'))
    ap.add_argument('--label',default='Development container · affinity disabled · not Discovery results')
    args=ap.parse_args()
    with (args.input/'scaling.csv').open() as f:
        rows=list(csv.DictReader(f))
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,
                         'axes.spines.top':False,'axes.spines.right':False,'text.color':'#17263c'})
    fig,axes=plt.subplots(1,2,figsize=(10.5,4.3),layout='constrained')
    for ax,mode,color,title in zip(axes,['openmp','mpi'],['#008d83','#7557c6'],
                                   ['OpenMP: fixed thermal stencil','MPI: fixed 27-case sweep']):
        group=sorted([r for r in rows if r['mode']==mode],key=lambda r:int(r['workers']))
        x=[int(r['workers']) for r in group]
        y=[float(r['speedup']) for r in group]
        base=float(group[0]['median_seconds'])
        low=[v-base/float(r['max_seconds']) for v,r in zip(y,group)]
        high=[base/float(r['min_seconds'])-v for v,r in zip(y,group)]
        ax.plot(x,x,ls='--',color='#b8c0ca',label='Ideal')
        ax.errorbar(x,y,yerr=[low,high],color=color,marker='o',lw=2,capsize=4,label='Measured median')
        for a,b in zip(x,y): ax.annotate(f'{b:.2f}×',(a,b),xytext=(7,-16),textcoords='offset points',color=color,weight='bold')
        ax.set_xticks(x)
        ax.set_xlabel('Threads' if mode=='openmp' else 'MPI ranks (one thread each)')
        ax.set_ylabel('Speedup over one worker')
        ax.set_title(title,fontsize=12,weight='bold')
        ax.set_ylim(.5,max(x)+.4);ax.grid(alpha=.15)
    axes[0].legend(frameon=False,fontsize=9)
    fig.suptitle('Local strong scaling | three randomized repeats',fontsize=15,weight='bold')
    fig.supxlabel(args.label+'\nError bars: observed runtime range transformed to speedup',fontsize=9)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(args.output,dpi=150)
    plt.close(fig)


if __name__=='__main__':
    main()
