"""Rebuild Extended Data Fig 2 (per-seed test AUC by configuration).

The original figure labelled the 0.698 arm as "gated attention (control)". Its own args.txt records
`"aggregation": "improved_attention"`, i.e. a multi-head attention variant with ReZero-initialised
output projection, so the label was wrong. This rewrite reads the per-seed metrics directly from the
experiment directories and labels that arm accurately.

Values are means across 5 seeds with population SD (ddof=0), matching Table 2.
"""
import glob
import json
import os

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

RESULTS = r'K:\TCGA-BRCA\mil\results_800'
OUT = r'E:\work\HistoPrognostics-main\_workspace\figures\ED2_fold_level_cv'

# (directory, axis label, colour)
CONFIGS = [
    ('exp800_baseline',        'deep MLP + focal-Tversky + SGD',           '#4A6FA5'),
    ('exp800_linear',          '+ linear head',                            '#4A6FA5'),
    ('exp800_linear_balance',  '+ balanced sampling',                      '#4A6FA5'),
    ('exp800_linear_bce',      '+ BCE loss',                               '#4A6FA5'),
    ('exp800_linear_adam',     '+ Adam (final image model)',               '#4A6FA5'),
    ('exp800_linear_vbs',      '+ virtual batch norm (control)',           '#8C8C8C'),
    ('exp800_att_adam',        'multi-head attention + ReZero (control)',  '#8C8C8C'),
    ('exp800_shallow_adam',    'shallow MLP + Adam (control)',             '#8C8C8C'),
    ('exp800_clinical_adam',   'clinical-only (NMIL recipe)',              '#6BAA75'),
]

INK = '#222222'
GRAY = '#666666'


def per_seed(d):
    aucs = []
    for f in sorted(glob.glob(os.path.join(RESULTS, d, '*best_metrics.json'))):
        try:
            m = json.load(open(f, encoding='utf-8'))
            a = m.get('AUCtest') or m.get('auc_test') or m.get('test_auc')
            if a is not None:
                aucs.append(float(a))
        except (json.JSONDecodeError, OSError):
            continue
    return aucs


def main():
    rows = []
    for d, lab, col in CONFIGS:
        a = per_seed(d)
        if a:
            rows.append((lab, col, np.array(a)))
    # the fusion arm has no per-seed files (it is derived post hoc), so it is not plotted here;
    # its ensemble value appears in Table 3 and in Extended Data Fig 2 of the manuscript text.

    fig, ax = plt.subplots(figsize=(7.2, 3.2), dpi=300)
    for i, (lab, col, a) in enumerate(rows):
        jitter = np.linspace(-0.09, 0.09, len(a))
        ax.scatter(np.full(len(a), i) + jitter, a, s=13, color=col,
                   edgecolor='white', linewidth=0.4, zorder=3)
        mean, sd = a.mean(), a.std(ddof=0)
        ax.hlines(mean, i - 0.26, i + 0.26, color=col, lw=1.5, zorder=4)
        ax.text(i + 0.30, mean, f'{mean:.3f} ± {sd:.3f}', va='center',
                fontsize=5.8, color=INK)

    ax.axhline(0.5, color='#B54A4A', lw=0.7, ls=(0, (3, 2)))
    ax.text(len(rows) - 0.4, 0.504, 'chance', fontsize=5.5, color='#B54A4A', ha='right')

    ax.set_xticks(range(len(rows)))
    ax.set_xticklabels([r[0] for r in rows], rotation=32, ha='right', fontsize=5.6)
    ax.set_ylabel('Test AUC', fontsize=7)
    ax.set_ylim(0.46, 0.86)
    ax.tick_params(labelsize=6, length=2.5)
    ax.set_title('Extended Data Fig 2 | Per-seed test AUC (5 seeds per configuration)',
                 loc='left', fontsize=8.5, color=INK)
    for side in ('top', 'right'):
        ax.spines[side].set_visible(False)
    ax.spines['left'].set_color(GRAY)
    ax.spines['bottom'].set_color(GRAY)

    fig.tight_layout()
    for ext in ('png', 'pdf'):
        fig.savefig(f'{OUT}.{ext}', dpi=300, bbox_inches='tight')
    print('saved', OUT)
    for lab, _, a in rows:
        print(f'  {lab:42s} mean={a.mean():.3f} sd(ddof=0)={a.std(ddof=0):.3f} n={len(a)}')


if __name__ == '__main__':
    main()
