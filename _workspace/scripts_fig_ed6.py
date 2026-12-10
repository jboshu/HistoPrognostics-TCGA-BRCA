# -*- coding: utf-8 -*-
"""Extended Data figure — cross-site (TSS-held-out) validation layer.

Adds a third rung to the validation ladder already in Fig 3: internal test -> L1 random
holdout -> pooled leave-one-institution-out. Panel b deliberately shows every held-out site
rather than the pooled estimate alone, because BH is the one site where the image arm did not
collapse (AUC 0.769, but with seed-level spread 0.435-0.821); hiding it would be selection.
"""
import json
import os

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.metrics import roc_curve, roc_auc_score

WS = r'C:\Users\62549\.qoderworkcn\workspace\mr4nky7g2c887v1p'
L1 = r'E:\work\HistoPrognostics-main\L1_holdout'
TSS = r'E:\work\HistoPrognostics-main\_workspace\tss_experiment'
FIGDIR = r'E:\work\HistoPrognostics-main\_workspace\figures'

plt.rcParams.update({
    'font.family': 'sans-serif', 'font.sans-serif': ['Arial', 'DejaVu Sans'],
    'font.size': 7, 'axes.linewidth': 0.7, 'axes.labelsize': 7.2,
    'xtick.labelsize': 6.4, 'ytick.labelsize': 6.4, 'legend.fontsize': 6.0,
    'pdf.fonttype': 42, 'ps.fonttype': 42, 'axes.titlesize': 7.8, 'axes.titlepad': 4.0,
    'legend.handlelength': 1.2, 'legend.borderpad': 0.3, 'legend.labelspacing': 0.32,
})
C_IMG, C_FUS, C_CLN = '#4878CF', '#EE854A', '#6ACC65'
GRAY = '#666666'
INK = '#1A202C'
PANEL = dict(fontsize=7.8, fontweight='bold')
COLS = {'image': C_IMG, 'fusion': C_FUS, 'clinical': C_CLN}
NAMES = {'image': 'Image', 'fusion': 'Fusion', 'clinical': 'Clinical'}


def despine(ax):
    for s in ['top', 'right']:
        ax.spines[s].set_visible(False)


def save(fig, name):
    fig.savefig(os.path.join(FIGDIR, name + '.png'), dpi=300, bbox_inches='tight',
                facecolor='white', pad_inches=0.04)
    fig.savefig(os.path.join(FIGDIR, name + '.pdf'), bbox_inches='tight',
                facecolor='white', pad_inches=0.04)
    plt.close(fig)
    print('saved', name)


def main():
    res = json.load(open(os.path.join(L1, 'l1_eval_results.json'), encoding='utf-8'))
    pooled = json.load(open(os.path.join(TSS, 'tss_pooled_loo.json'), encoding='utf-8'))
    per_site = pd.read_csv(os.path.join(TSS, 'tss_leave_one_out_summary.csv'))
    early = json.load(open(os.path.join(TSS, 'tss_results_BH_A2_A8.json'), encoding='utf-8'))

    int_auc = {m: res['delong_vs_internal'][m]['internal_AUC'] for m in COLS}
    l1_auc = {m: [x for x in res['models'] if x['model'] == m][0]['AUC'] for m in COLS}
    l1_ci = {m: [x for x in res['models'] if x['model'] == m][0]['AUC_CI95'] for m in COLS}

    fig = plt.figure(figsize=(7.3, 2.75))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.35, 1.15, 1.0], wspace=0.42)

    # ---- (a) three validation rungs ----
    ax = fig.add_subplot(gs[0, 0])
    rungs = [('Internal\ntest', int_auc, None),
             ('Random\nholdout', l1_auc, l1_ci),
             ('Cross-site\n(TSS-out)', {m: pooled[m]['auc'] for m in COLS},
              {m: pooled[m]['ci95'] for m in COLS})]
    w = 0.26
    xs = np.arange(len(rungs))
    for k, m in enumerate(['image', 'fusion', 'clinical']):
        vals = [r[1][m] for r in rungs]
        lo = [r[2][m][0] if r[2] else None for r in rungs]
        hi = [r[2][m][1] if r[2] else None for r in rungs]
        off = (k - 1) * w
        ax.bar(xs + off, vals, w * 0.9, color=COLS[m], edgecolor='white', lw=0.4,
               label=NAMES[m])
        for xi, v, l, h in zip(xs + off, vals, lo, hi):
            if l is not None:
                ax.plot([xi, xi], [l, h], color='#333333', lw=0.7, zorder=4)
            ax.text(xi, v + 0.012, f'{v:.2f}', ha='center', fontsize=5.6, zorder=5)
    ax.axhline(0.5, ls='--', lw=0.7, color='#C44E52')
    ax.set_xticks(xs, [r[0] for r in rungs], fontsize=5.9)
    ax.set_xlim(-0.55, 2.55)
    ax.set_ylim(0.38, 0.90)
    ax.set_ylabel('AUC')
    ax.set_title('a | Validation ladder', loc='left', **PANEL)
    ax.text(0.02, 0.97, 'dashed = chance', transform=ax.transAxes, ha='left', va='top',
            fontsize=5.4, color='#C44E52')
    ax.legend(frameon=False, loc='upper right', fontsize=5.6, ncol=1,
              bbox_to_anchor=(1.02, 1.0))
    despine(ax)

    # ---- (b) per-site AUC ----
    ax = fig.add_subplot(gs[0, 1])
    sites = list(early['held_out_tss']) if False else sorted(per_site['tss'].unique())
    n_ev = per_site.groupby('tss')['events'].first()
    order = sorted(sites, key=lambda s: -n_ev[s])
    for k, m in enumerate(['image', 'fusion', 'clinical']):
        sub = per_site[per_site['arm'] == m].set_index('tss').loc[order]
        ax.plot(sub['auc_ens'].values, np.arange(len(order)) + (k - 1) * 0.22,
                'o', color=COLS[m], ms=4.0, label=NAMES[m],
                mec='white', mew=0.6)
    ax.axvline(0.5, ls='--', lw=0.7, color='#C44E52')
    ax.set_yticks(range(len(order)), [f'{s} (n={n_ev[s]})' for s in order], fontsize=6.0)
    ax.invert_yaxis()
    ax.set_xlim(0.30, 0.95)
    ax.set_xlabel('AUC on the held-out site')
    ax.set_title('b | Leave-one-site-out', loc='left', **PANEL)
    h, l = ax.get_legend_handles_labels()
    ax.legend(h, l, frameon=False, loc='lower right', fontsize=5.6)
    despine(ax)

    # ---- (c) pooled ROC ----
    ax = fig.add_subplot(gs[0, 2])
    oof = pd.read_csv(os.path.join(TSS, 'tss_oof_predictions.csv'))
    for m in ['image', 'fusion', 'clinical']:
        fpr, tpr, _ = roc_curve(oof['y'].values, oof[f'score_{m}'].values)
        ax.plot(fpr, tpr, color=COLS[m], lw=1.5,
                label=f"{NAMES[m]}: {pooled[m]['auc']:.3f}")
    ax.plot([0, 1], [0, 1], ls='--', lw=0.7, color=GRAY)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1.02)
    ax.set_xlabel('1 - specificity')
    ax.set_ylabel('Sensitivity')
    ax.set_title('c | Pooled cross-site ROC', loc='left', **PANEL)
    n = pooled['image']['n']
    ev = pooled['image']['events']
    ax.text(0.5, -0.30, f'n = {n} patients, {ev} events\n(one score per patient)',
            transform=ax.transAxes, ha='center', va='top', fontsize=5.4, color=GRAY)
    ax.legend(loc='lower right', frameon=False, fontsize=5.6)
    despine(ax)

    fig.subplots_adjust(bottom=0.30, top=0.90)
    save(fig, 'Fig5_cross_site_validation')


if __name__ == '__main__':
    main()
