# -*- coding: utf-8 -*-
"""CPTAC-BRCA cross-consortium mechanistic replication figure (supplementary).

This figure is deliberately NOT an ROC/AUC figure. CPTAC-BRCA has no public recurrence
endpoint: PDC's FollowUp records for its breast cases carry progression_or_recurrence,
days_to_progression and days_to_recurrence all null, and GDC's days_to_last_follow_up and
vital_status are likewise null. Only censoring times exist, with zero events, so a C-index
cannot be estimated and no discrimination claim can be made.

What the figure does show is the manuscript's mechanism claim, tested in a fourth consortium
without labels:
  a) score distribution across the four validation cohorts (internal -> L1 -> TSS -> CPTAC)
  b) the monotone variance ladder, with mean held roughly constant
  c) the tile-count confound check (spread does NOT widen with more tissue)
  d) score by pathological stage (no gradient, matching TCGA's rho ~ 0.01)
"""
import json
import os

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy import stats

ROOT = r'E:\work\HistoPrognostics-main'
WS = os.path.join(ROOT, '_workspace')
FIGDIR = os.path.join(WS, 'figures')

plt.rcParams.update({
    'font.family': 'sans-serif', 'font.sans-serif': ['Arial', 'DejaVu Sans'],
    'font.size': 7, 'axes.linewidth': 0.7, 'axes.labelsize': 7.2,
    'xtick.labelsize': 6.4, 'ytick.labelsize': 6.4, 'legend.fontsize': 6.0,
    'pdf.fonttype': 42, 'ps.fonttype': 42, 'axes.titlesize': 7.8, 'axes.titlepad': 4.0,
})
C_IMG = '#4878CF'
GRAY = '#666666'
INK = '#1A202C'
PANEL = dict(fontsize=7.8, fontweight='bold')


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


def load_scores():
    """Return (layers, cptac_scores). Keys are short labels to keep panel a readable."""
    layers = {}
    p = r'C:\Users\62549\.qoderworkcn\workspace\mr4nky7g2c887v1p\test_predictions_157.csv'
    if os.path.isfile(p):
        layers['Internal'] = pd.read_csv(p)['linear_adam_ensemble'].dropna().values
    p = os.path.join(ROOT, 'L1_holdout', 'holdout_predictions.csv')
    if os.path.isfile(p):
        layers['Holdout'] = pd.read_csv(p)['image_ensemble'].dropna().values
    p = os.path.join(WS, 'tss_experiment', 'tss_oof_predictions.csv')
    if os.path.isfile(p):
        layers['TSS'] = pd.read_csv(p)['score_image'].dropna().values
    p = os.path.join(WS, 'cptac_image_scores.csv')
    s = pd.read_csv(p).dropna(subset=['score'])
    mp = os.path.join(WS, 'cptac_mpp.csv')
    if os.path.isfile(mp):
        s = s.merge(pd.read_csv(mp), on='case', how='left')
        s['obj'] = (10.0 / s['mpp_um']).round(0)
        v20 = s[s.obj == 20]['score'].dropna().values
        v40 = s[s.obj == 40]['score'].dropna().values
        if len(v20) >= 3:
            layers['C 20x'] = v20          # scale-matched to TCGA
        if len(v40) >= 3:
            layers['C 40x'] = v40
    else:
        layers['CPTAC'] = s['score'].values
    return layers, s


def main():
    layers, cptac = load_scores()
    names = list(layers.keys())
    fig = plt.figure(figsize=(7.4, 2.45))
    gs = fig.add_gridspec(1, 4, width_ratios=[1.55, 1.05, 0.95, 1.0], wspace=0.72)

    # ---- (a) score distributions ----
    ax = fig.add_subplot(gs[0, 0])
    pos = np.arange(len(names))
    for i, n in enumerate(names):
        v = layers[n]
        is_c = n.startswith('CPTAC')
        ax.scatter(np.random.default_rng(i).normal(i, 0.055, len(v)), v, s=2.2,
                   color=C_IMG if is_c else GRAY, alpha=0.30, lw=0, rasterized=True)
        bp = ax.boxplot([v], positions=[i], widths=0.42, patch_artist=True,
                        showfliers=False, zorder=3)
        for b in bp['boxes']:
            b.set(facecolor='none', edgecolor=C_IMG if is_c else INK, lw=1.0)
        for k in ('whiskers', 'caps', 'medians'):
            for b in bp[k]:
                b.set(color=C_IMG if is_c else INK, lw=0.9)
        ax.text(i, 0.665, f'{np.std(v, ddof=1):.3f}', ha='center', fontsize=5.4,
                color=C_IMG if is_c else GRAY,
                fontweight='bold' if is_c else 'normal')
    ax.set_xticks(pos, names, fontsize=5.4, rotation=18, ha='right')
    ax.set_ylabel('Frozen image-head score')
    ax.set_title('a | Score spread', loc='left', **PANEL)
    ax.set_ylim(0.40, 0.685)
    despine(ax)

    # ---- (b) variance ladder ----
    ax = fig.add_subplot(gs[0, 1])
    sds = [np.std(layers[n], ddof=1) for n in names]
    x = np.arange(len(names))
    cols = [GRAY, GRAY, GRAY, C_IMG, '#9AB6D8']
    ax.bar(x, sds, color=cols, width=0.62, edgecolor='white', lw=0.4)
    for i, v in enumerate(sds):
        ha = 'left' if i == 0 else 'center'
        dx = 0.06 if i == 0 else 0
        ax.text(i + dx, v + 0.0013, f'{v:.4f}', ha=ha, fontsize=5.6,
                fontweight='bold' if i == 3 else 'normal',
                color=C_IMG if (i == 3 and len(sds) == 4) else (C_IMG if i == 3 else INK))
    ax.set_xticks(x, ['Int', 'L1', 'TSS', 'C20', 'C40'], fontsize=5.0)
    ax.set_ylabel('Score SD')
    ax.set_ylim(0, max(sds) * 1.20)
    ax.set_title('b | Variance ladder', loc='left', **PANEL)
    ax.text(0.5, 0.96, 'mean 0.477-0.493', transform=ax.transAxes, ha='center',
            fontsize=5.0, color=GRAY, va='top')
    despine(ax)

    # ---- (c) tile-count confound check, computed within each magnification ----
    ax = fig.add_subplot(gs[0, 2])
    labs, vals, ns = [], [], []
    for obj, tag in [(20, '20x'), (40, '40x')]:
        g = cptac[cptac.get('obj') == obj] if 'obj' in cptac.columns else cptac.iloc[0:0]
        if len(g) < 6:
            continue
        med = g.tiles.median()
        for lo_lab, sub in [('low', g[g.tiles < med]), ('high', g[g.tiles >= med])]:
            if len(sub) >= 3:
                labs.append(f'{tag}\n{lo_lab}')
                vals.append(sub.score.std(ddof=1))
                ns.append(len(sub))
    ax.bar(np.arange(len(vals)), vals, color='#9AB6D8', width=0.62, edgecolor='white', lw=0.4)
    for i, (v, n) in enumerate(zip(vals, ns)):
        ax.text(i, v + 0.0006, f'{v:.4f}', ha='center', fontsize=5.6)
        ax.text(i, v + 0.0016, f'n={n}', ha='center', fontsize=5.0, color=GRAY)
    ax.set_xticks(range(len(labs)), labs, fontsize=5.4)
    ax.set_ylabel('Score SD')
    ax.set_ylim(0, max(vals) * 1.32 if vals else 1)
    ax.set_xlabel('tiles below / above median', labelpad=1.5, fontsize=6.0)
    ax.set_title('c | Tissue quantity', loc='left', **PANEL)
    despine(ax)

    # ---- (d) score by stage ----
    ax = fig.add_subplot(gs[0, 3])
    cl = os.path.join(WS, 'cptac_clinical_clin7.csv')
    if os.path.isfile(cl):
        c = pd.read_csv(cl)
        cptac2 = cptac.copy()
        cptac2['patient_id'] = cptac2['case'].astype(str).str.split('_').str[0]
        m = cptac2.merge(c, on='patient_id', how='inner')
        order = ['Stage I', 'Stage II', 'Stage III']
        data = [m[m.Stage == s]['score'].dropna().values for s in order]
        keep = [i for i, d in enumerate(data) if len(d) >= 3]
        bp = ax.boxplot([data[i] for i in keep], positions=keep, widths=0.5,
                        patch_artist=True, showfliers=False)
        for b in bp['boxes']:
            b.set(facecolor='#E8EEF7', edgecolor=INK, lw=0.9)
        for k in ('whiskers', 'caps', 'medians'):
            for b in bp[k]:
                b.set(color=INK, lw=0.9)
        for i in keep:
            ax.scatter(np.random.default_rng(i).normal(i, 0.045, len(data[i])), data[i],
                       s=3.0, color=C_IMG, alpha=0.55, lw=0, rasterized=True)
        rho_p = m.dropna(subset=['Stage'])
        smap = {'Stage I': 1, 'Stage II': 2, 'Stage III': 3, 'Stage IV': 4}
        rho_p = rho_p.assign(so=rho_p.Stage.map(smap)).dropna(subset=['so'])
        rho, pv = stats.spearmanr(rho_p.score, rho_p.so)
        ax.set_xticks(range(len(order)), ['I', 'II', 'III'], fontsize=6.2)
        ax.text(0.03, 0.04, f'rho={rho:+.2f}, p={pv:.2f}', transform=ax.transAxes,
                fontsize=5.6, color=GRAY)
    ax.set_xlabel('Pathological stage', labelpad=1.5)
    ax.set_ylabel('Score')
    ax.set_title("d | No stage trend", loc='left', **PANEL)
    despine(ax)

    fig.text(0.5, -0.10,
             'CPTAC-BRCA has no public recurrence endpoint (PDC/GDC follow-up fields null), '
             'so no AUC is computed. Panels a-c test score collapse without labels.',
             ha='center', fontsize=5.4, color=GRAY)
    save(fig, 'FigS1_cptac_cross_consortium')


if __name__ == '__main__':
    main()
