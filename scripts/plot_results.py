#!/usr/bin/env python3
"""Build repository figures directly from HeatShift CSV files; no fabricated data."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.colors import Normalize

POLICIES = ['immediate', 'carbon', 'carbon_thermal']
LABELS = ['Immediate', 'Carbon aware', 'Carbon + thermal']
COLORS = ['#69788c', '#7557c6', '#008d83']
SCENARIOS = ['normal', 'heatwave', 'cooling_failure']
TITLES = ['Normal cooling', 'Heatwave', 'Cooling failure']
INK = '#17263c'


def load(path):
    with Path(path).open() as f:
        return list(csv.DictReader(f))


def numeric(path):
    return np.genfromtxt(path, delimiter=',', names=True)


def style():
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
        'axes.spines.top': False, 'axes.spines.right': False,
        'axes.labelcolor': INK, 'text.color': INK, 'xtick.color': INK,
        'ytick.color': INK, 'axes.titleweight': 'bold', 'figure.facecolor': 'white',
        'axes.edgecolor': '#ced5dd', 'savefig.facecolor': 'white'})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', type=Path, default=Path('results/local'))
    parser.add_argument('--study', type=Path, default=Path('results/study'))
    parser.add_argument('--out', type=Path, default=Path('assets'))
    parser.add_argument('--skip-gif', action='store_true')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    style()
    meta = json.loads((args.input / 'run.json').read_text())
    if not meta.get('trace_files'):
        parser.error('--input must be a run with trace files; omit --no-traces when simulating')
    seed = meta['seed']
    summary = load(args.study / 'summary.csv') if (args.study / 'summary.csv').exists() else load(args.input / 'summary.csv')
    seeds = sorted({int(r['seed']) for r in summary})
    n = len(seeds)
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 5.2))
    fig.subplots_adjust(left=.06, right=.99, bottom=.19, top=.77, wspace=.30)
    for ax, metric, title, unit in zip(axes,
        ['carbon_kg', 'hot_area_hours', 'peak_c'],
        ['Estimated operational emissions', 'Exposure above 32°C', 'Sampled peak temperature'],
        ['kg CO₂', 'm² · hours', '°C']):
        x = np.arange(3)
        for j, policy in enumerate(POLICIES):
            groups = [[float(r[metric]) for r in summary if r['scenario']==scenario and r['policy']==policy] for scenario in SCENARIOS]
            mean = [np.mean(g) for g in groups]
            spread = [np.std(g, ddof=1) if len(g)>1 else 0 for g in groups]
            ax.bar(x+(j-1)*.24, mean, .22, color=COLORS[j], label=LABELS[j], yerr=spread,
                   capsize=3, error_kw={'linewidth': 1, 'ecolor': INK})
        ax.set_xticks(x, ['Normal', 'Heatwave', 'Failure'])
        ax.set_title(title, fontsize=11, pad=12)
        ax.set_ylabel(unit)
        ax.grid(axis='y', alpha=.15)
        ax.set_axisbelow(True)
        if metric=='peak_c':
            ax.axhline(32, color='#df674f', ls='--', lw=1)
            ax.set_ylim(20, max(float(r['peak_c']) for r in summary)+2)
    fig.legend(*axes[0].get_legend_handles_labels(), frameon=False,
               loc='upper center', bbox_to_anchor=(.5,.91), ncol=3, fontsize=10)
    fig.suptitle('HeatShift  |  Cleaner hours can come with thermal costs', fontsize=18, weight='bold', y=.99)
    fig.text(.5,.035,f'Synthetic 12-hour experiments · {n} workload seed(s) · identical jobs across policies · bars: mean ± sample SD', ha='center', fontsize=10)
    fig.savefig(args.out / 'overview.png', dpi=160)
    plt.close(fig)

    traces = [numeric(args.input / f'seed_{seed}' / f'heatwave_{p}' / 'trace.csv') for p in POLICIES]
    fig, axes = plt.subplots(3, 1, figsize=(11, 7.7), sharex=True, layout='constrained')
    axes[0].plot(traces[0]['hour'], traces[0]['carbon_g_kwh'], color='#7557c6', lw=2)
    axes[0].set_ylabel('Grid intensity\n(g CO₂ / kWh)')
    twin = axes[0].twinx()
    twin.plot(traces[0]['hour'], traces[0]['supply_c'], color='#df674f', ls='--', lw=2)
    twin.set_ylabel('Supply temperature (°C)', color='#bf513c')
    for j, t in enumerate(traces):
        axes[1].plot(t['hour'], t['active_jobs'], color=COLORS[j], lw=1.6, label=LABELS[j])
        axes[2].plot(t['hour'], t['peak_c'], color=COLORS[j], lw=1.8)
    axes[1].set_ylabel('Active jobs / racks')
    axes[1].legend(ncol=3, frameon=False, fontsize=9, loc='upper left')
    axes[2].set_ylabel('Peak grid\ntemperature (°C)')
    axes[2].axhline(32, color='#df674f', ls='--', lw=1)
    axes[2].set_xlabel('Simulated hours since start')
    for ax in axes:
        ax.set_xlim(0, 12)
        ax.grid(alpha=.15)
    fig.suptitle(f'Heatwave case | the cleanest electricity overlaps the hottest period\nIllustrative workload seed {seed}; synthetic inputs', fontsize=14, weight='bold')
    fig.savefig(args.out / 'heatwave_timeline.png', dpi=150)
    plt.close(fig)

    frames = []
    for policy in POLICIES:
        raw = np.loadtxt(args.input / f'seed_{seed}' / f'cooling_failure_{policy}' / 'frames.csv', delimiter=',', skiprows=1)
        frames.append(raw[:, 1:].reshape(-1, meta['ny'], meta['nx']))
    hours = raw[:,0]/12
    fig, axes = plt.subplots(1, 3, figsize=(12.6, 4.7), layout='constrained')
    norm = Normalize(vmin=22, vmax=42)
    images=[]
    for j, ax in enumerate(axes):
        image = ax.imshow(frames[j][0], origin='lower', extent=[0,12,0,8], cmap='inferno', norm=norm, interpolation='nearest')
        images.append(image)
        ax.set_title(LABELS[j], color=COLORS[j], fontsize=13)
        ax.set_xlabel('Room x (m)')
        if j==0: ax.set_ylabel('Room y (m)')
        for row in range(4):
            for col in range(6):
                from matplotlib.patches import Rectangle
                ax.add_patch(Rectangle((.6+col*2,.6+row*2),.8,.8,fill=False,edgecolor='white',linewidth=.5,alpha=.65))
        ax.axvline(4, color='#7adbd2', ls='--', lw=1)
    fig.colorbar(images[0], ax=axes, shrink=.7, label='Effective temperature (°C)', pad=.02)
    title = fig.suptitle('', fontsize=16, weight='bold')
    fig.supxlabel('Synthetic cooling failure: left third loses 80% of cooling conductance during hours 4–8 | same color scale', fontsize=10)
    def update(k):
        for j, image in enumerate(images): image.set_data(frames[j][k])
        state = 'DEGRADED COOLING' if 4 <= hours[k] < 8 else 'NORMAL COOLING'
        title.set_text(f'HeatShift | hour {hours[k]:04.1f} | {state}')
        return images
    update(int(np.argmin(abs(hours-6))))
    fig.savefig(args.out / 'thermal_maps.png', dpi=150)
    if not args.skip_gif:
        animation = FuncAnimation(fig, update, frames=len(hours), interval=160, blit=False)
        animation.save(args.out / 'heatshift.gif', writer=PillowWriter(fps=6), dpi=85)
    plt.close(fig)

    # A generated numerical table for the README; every value comes from summary.csv.
    lines = ['<!-- Generated by scripts/plot_results.py. -->',
        f'Results are means over {n} synthetic workloads (seeds {min(seeds)}–{max(seeds)}).', '',
        '| Scenario | Policy | Emissions (kg CO₂) | Peak (°C) | Exposure (m²·h) | On time |',
        '|---|---|---:|---:|---:|---:|']
    for scenario, title in zip(SCENARIOS, TITLES):
        for policy, label in zip(POLICIES, LABELS):
            group = [r for r in summary if r['scenario']==scenario and r['policy']==policy]
            means = [np.mean([float(r[k]) for r in group]) for k in ['carbon_kg','peak_c','hot_area_hours','on_time']]
            on_time = sum(int(r['on_time']) for r in group)
            lines.append(f'| {title} | {label} | {means[0]:.2f} | {means[1]:.2f} | {means[2]:.2f} | {on_time}/{420*len(group)} |')
    (args.out / 'results_table.md').write_text('\n'.join(lines)+'\n')
    print(f'Wrote figures to {args.out}; {n} seed(s) in summary charts.')


if __name__=='__main__':
    main()
