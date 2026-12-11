# -*- coding: utf-8 -*-
"""Main-text figures (Fig 1-4) — v2, layout-repaired.

Fixes vs v1:
  Fig1 - pipeline boxes widened to fit their labels; arrows no longer collide with text;
         verdict/quadrant boxes resized so text stays inside the rounded frame;
         FancyBboxPatch mutation_aspect now matches the figure aspect (was 0.5, distorting corners).
  Fig2 - panel b converted to horizontal bars (7 rotated two-line labels were unreadable);
         panel a x-labels shortened to 3 short lines; 'chance' label moved off the last bar.
  Fig3 - panel a DeLong p-values moved into the y-tick labels (they previously printed on top of
         the confidence intervals); panel b annotation given headroom; panel d legend moved.
  Fig4 - v1 drew its four facet panels into gs[0,0..1,1], the exact cells already owned by the
         C-index and HR panels, so panels overplotted each other. Rebuilt on a clean 2x2 grid:
         facets merged into two grouped-bar panels, forest plot regrouped by paradigm, and the
         stage-adjustment note lifted out of the axes to the figure footer.

Data sources are read-only (no re-inference). Output: _workspace/figures (PNG 300 dpi + PDF).
"""
import os
import json

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from sklearn.metrics import roc_curve, roc_auc_score

WS = r'C:\Users\62549\.qoderworkcn\workspace\mr4nky7g2c887v1p'
L1 = r'E:\work\HistoPrognostics-main\L1_holdout'
FIGDIR = r'E:\work\HistoPrognostics-main\_workspace\figures'
os.makedirs(FIGDIR, exist_ok=True)
RNG = np.random.default_rng(0)

plt.rcParams.update({
    'font.family': 'sans-serif', 'font.sans-serif': ['Arial', 'DejaVu Sans'],
    'font.size': 7, 'axes.linewidth': 0.7, 'axes.labelsize': 7.2, 'axes.titlesize': 8,
    'xtick.labelsize': 6.4, 'ytick.labelsize': 6.4, 'legend.fontsize': 6.2,
    'xtick.major.width': 0.7, 'ytick.major.width': 0.7, 'figure.dpi': 150,
    'pdf.fonttype': 42, 'ps.fonttype': 42,
    'axes.titlesize': 7.8, 'axes.titlepad': 4.0,
    'legend.handlelength': 1.2, 'legend.borderpad': 0.3, 'legend.labelspacing': 0.32,
})

C_IMG, C_FUS, C_CLN = '#4878CF', '#EE854A', '#6ACC65'
C_POS, C_NEG = '#C44E52', '#9AA0A6'
GRAY = '#666666'
INK = '#1A202C'
PANEL = dict(fontsize=7.8, fontweight='bold')
MODEL_STYLE = {'image': (C_IMG, 'Image (Phikon-v2 + NMIL)'),
               'fusion': (C_FUS, 'Fusion (image + clinical)'),
               'clinical': (C_CLN, 'Clinical (7 variables)')}


def despine(ax, left=True, bottom=True):
    for s in ['top', 'right']:
        ax.spines[s].set_visible(False)
    ax.spines['left'].set_visible(left)
    ax.spines['bottom'].set_visible(bottom)


def save(fig, name, tight=True):
    kw = dict(facecolor='white')
    if tight:
        kw.update(bbox_inches='tight', pad_inches=0.04)
    else:
        kw.update(bbox_inches=None)
    fig.savefig(os.path.join(FIGDIR, name + '.png'), dpi=300, **kw)
    fig.savefig(os.path.join(FIGDIR, name + '.pdf'), **kw)
    plt.close(fig)
    print('saved', name)


# ---------------- load ----------------
ip = pd.read_csv(os.path.join(WS, 'test_predictions_157.csv'))
hp = pd.read_csv(os.path.join(L1, 'holdout_predictions.csv'))
hp = hp[hp['recurrence_label'].isin(['Yes', 'No'])].copy()
yi = ip['y'].values.astype(int)
ye = hp['y_bin'].values.astype(int)
res = json.load(open(os.path.join(L1, 'l1_eval_results.json'), encoding='utf-8'))
supp = json.load(open(os.path.join(WS, 'l1_supplementary_analysis.json'), encoding='utf-8'))
cvsum = pd.read_csv(os.path.join(WS, 'internal_cv_summary.csv'))
tierA = json.load(open(os.path.join(WS, 'surv_tierA_results_v2.json'), encoding='utf-8'))
phase1 = json.load(open(os.path.join(WS, 'phase1_summary.json'), encoding='utf-8'))

INT_COL = {'image': 'linear_adam_ensemble', 'fusion': 'clinical_adam_ensemble',
           'clinical': 'clinical_only_auc_ensemble'}
EXT_COL = {'image': 'image_ensemble', 'fusion': 'fusion_ensemble', 'clinical': 'clinical_ensemble'}
FOLD_COL = {'image': [f'linear_adam_fold{k}' for k in range(5)],
            'fusion': [f'clinical_adam_fold{k}' for k in range(5)],
            'clinical': [f'clinical_only_auc_fold{k}' for k in range(5)]}
EXT_FOLD = {m: [f'{m}_fold{k}' for k in range(5)] for m in ['image', 'fusion', 'clinical']}


def boot_ci_auc(y, s, n=2000):
    aucs, N = [], len(y)
    for _ in range(n):
        idx = RNG.integers(0, N, N)
        if len(np.unique(y[idx])) < 2:
            continue
        aucs.append(roc_auc_score(y[idx], s[idx]))
    return np.percentile(aucs, [2.5, 97.5])


def ext_model(m):
    return [x for x in res['models'] if x['model'] == m][0]


# ============================================================
# Figure 1 — study design schematic
# ============================================================
def fig1():
    # exact 180 mm double-column width: the axes fill the canvas, so no tight-crop rescaling
    fig = plt.figure(figsize=(7.09, 6.05))
    ax = fig.add_axes([0.012, 0.008, 0.976, 0.984])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis('off')
    MA = 6.05 / 7.09   # keep rounded corners circular in a non-square axes

    def box(x, y, w, h, text, fc='#F2F5FA', ec='#4A5568', fs=5.8, lw=0.8,
            bold=False, tc=INK, pad=0.3):
        ax.add_patch(FancyBboxPatch((x, y), w, h,
                                    boxstyle=f'round,pad={pad},rounding_size=0.7',
                                    fc=fc, ec=ec, lw=lw, mutation_aspect=MA, zorder=2))
        ax.text(x + w / 2, y + h / 2, text, ha='center', va='center', fontsize=fs,
                fontweight='bold' if bold else 'normal', color=tc, linespacing=1.38, zorder=3)

    def arrow(x1, y1, x2, y2, c='#4A5568', lw=0.85):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle='-|>',
                                     mutation_scale=8, lw=lw, color=c,
                                     shrinkA=0.5, shrinkB=0.5, zorder=1))

    ax.text(50, 97.6, 'Study design: internal development and frozen external validation',
            ha='center', fontsize=8.2, fontweight='bold', color=INK)

    # ---- row 1: cohorts ----
    box(1.5, 84.5, 31, 9.5,
        'TCGA-BRCA internal cohort\nn = 783 (117 recurrences)\n'
        'Train 547 / Val 79 / Test 157\n5-seed CV on a fixed split',
        fc='#E8F0FE', bold=True)
    box(35.5, 86.8, 29, 4.9,
        'TCGA-BRCA 1,062 diagnostic WSIs\n1 slide per patient (dedup)', fc='white', fs=5.6)
    box(67.5, 84.5, 31, 9.5,
        'Independent holdout (L1)\nn = 262 (29 recurrences)\n'
        'zero patient overlap\nfrozen, no re-tuning',
        fc='#FDE8E8', bold=True)
    arrow(32.5, 88.5, 35.5, 88.5)
    arrow(64.5, 88.5, 67.5, 88.5)

    # ---- row 2: frozen pipeline ----
    pipe = [('WSI tiling\n20x, 512 px\nfront ROI', 1.5),
            ('Phikon-v2 (frozen)\nViT-L/16, 1024-d\ntile features', 26.5),
            ('NMIL aggregation\nmean-pool\ntile > region > slide', 51.5),
            ('Risk heads\nP(recurrence)\nper patient', 76.5)]
    for txt, x in pipe:
        box(x, 69.5, 22, 9.0, txt)
    for x in (23.5, 48.5, 73.5):
        arrow(x, 74.0, x + 3.0, 74.0)
    # route the cohort -> pipeline connector into the first tile step instead of dropping
    # it into the gap between two boxes
    ax.plot([50, 50], [84.5, 81.3], color='#4A5568', lw=0.85, zorder=1)
    ax.plot([50, 12.5], [81.3, 81.3], color='#4A5568', lw=0.85, zorder=1)
    arrow(12.5, 81.3, 12.5, 78.5)

    # ---- row 3: models ----
    box(1.5, 55.5, 27, 7.2, 'Image model\nlinear head (~2K params)')
    box(32.5, 55.5, 33, 7.2, 'Fusion model\n1024-d image + 7 clinical variables')
    box(69.5, 55.5, 29, 7.2, 'Clinical baseline\nlogistic regression (7 variables)')
    ax.text(50, 66.6, 'aggregated slide embeddings  >  three risk heads',
            ha='center', fontsize=5.5, color=GRAY)

    # ---- row 4: evaluations ----
    box(1.5, 39.5, 47, 11.5,
        'INTERNAL EVALUATION\n5-seed CV (mean +/- SD) + fixed test set (n = 157)\n'
        'survival: post-hoc Cox scores + end-to-end Cox (DFI/PFI)\n'
        'permutation test, DeLong, Spearman orthogonality',
        fc='#E8F0FE', fs=5.7)
    box(51.5, 39.5, 47, 11.5,
        'EXTERNAL VALIDATION (frozen)\n15 checkpoints (5 seeds x 3 models) averaged\n'
        'AUC / C-index vs internal, unpaired DeLong\n'
        'score-collapse diagnostics, paired bootstrap',
        fc='#FDE8E8', fs=5.7)
    arrow(15, 55.5, 15, 51.0)
    arrow(84, 55.5, 84, 51.0)

    # ---- row 5: four-quadrant closure ----
    box(1.5, 21.0, 97, 13.5,
        'FOUR-QUADRANT CLOSURE  (endpoint x paradigm;  values = image / fusion / clinical)\n'
        'classification, post-hoc:   internal 0.741 / 0.794 / 0.767   ->   external 0.516 / 0.670 / 0.699\n'
        'survival, post-hoc (internal):   C = 0.528 / 0.689 / 0.708       end-to-end Cox:   C = 0.563 / 0.677 / 0.679\n'
        'survival, external holdout (DFI):   C = 0.544 / 0.668 / 0.698',
        fc='#FFF8E1', fs=5.6)
    arrow(25, 39.5, 25, 34.5)
    arrow(75, 39.5, 75, 34.5)

    # ---- row 6: verdict ----
    box(4.0, 5.5, 92, 10.5,
        'Verdict: the histology-based increment does NOT generalize\n'
        '(image AUC 0.741 -> 0.516, internal vs external DeLong p = 0.011)\n'
        'The generalizable prognostic signal resides in clinical variables (stage-driven): 0.767 -> 0.699 (p = 0.385)',
        fc='#FFEBEE', ec='#C44E52', bold=True, fs=5.7, tc='#8B1A1A')
    arrow(50, 21.0, 50, 16.0)

    save(fig, 'Fig1_study_design', tight=False)


# ============================================================
# Figure 2 — internal model development
# ============================================================
def fig2():
    fig, axes = plt.subplots(1, 3, figsize=(7.8, 3.5),
                             gridspec_kw={'width_ratios': [1.55, 1.26, 0.86]})

    # ---- (a) ablation waterfall ----
    ax = axes[0]
    steps = [('Deep MLP\nFocalTversky\n+ SGD', 0.5352),
             ('+ linear\nhead', 0.5455),
             ('+ balanced\nsampling', 0.5620),
             ('BCE\n(vs\nTversky)', 0.7042),
             ('SGD\n-> Adam', 0.7324)]
    x = np.arange(len(steps))
    prev = 0.45
    for i, (lab, v) in enumerate(steps):
        if i == 0:
            ax.bar(x[i], v - prev, bottom=prev, color='#B0B7C3', width=0.6,
                   edgecolor='white', lw=0.4)
        else:
            ax.bar(x[i], v - prev, bottom=prev, color=C_IMG, width=0.6,
                   edgecolor='white', lw=0.4)
            ax.plot([x[i - 1] + 0.3, x[i] - 0.3], [prev, prev], ls=':', lw=0.7, color=GRAY)
            ax.text(x[i] + 0.32, (v + prev) / 2, f'+{v - prev:.3f}', fontsize=5.5,
                    color=INK, va='center', ha='left')
        ax.text(x[i], v + 0.007, f'{v:.3f}', ha='center', fontsize=6.2, fontweight='bold')
        prev = v
    ax.set_xticks(x, [s[0] for s in steps], fontsize=5.1)
    ax.set_xlim(-0.65, 4.95)
    ax.set_ylim(0.45, 0.80)
    ax.set_ylabel('Test AUC (5-seed CV mean)')
    ax.set_title('a | Single-variable ablation chain', loc='left', **PANEL)
    despine(ax)

    # ---- (b) aggregation / capacity / modality (horizontal) ----
    ax = axes[1]
    names = ['Deep MLP 12.6M', 'Virtual BN', 'Gated attention',
             'Shallow MLP 264K', 'Mean-pool (2K)',
             'Clinical logreg', 'Fusion (NMIL)']
    vals = [0.5352, 0.6420, 0.6976, 0.7090, 0.7324, 0.7448, 0.7856]
    errs = [0.0112, 0.0363, 0.0143, 0.0054, 0.0051, 0.0443, 0.0141]
    cols = [GRAY, GRAY, '#8FA9D0', '#8FA9D0', C_IMG, C_CLN, C_FUS]
    ypos = np.arange(len(names))[::-1]
    ax.barh(ypos, vals, xerr=errs, height=0.6, color=cols, edgecolor='white', lw=0.4,
            error_kw=dict(lw=0.8, capsize=1.8, ecolor='#333333'))
    for y, v, e in zip(ypos, vals, errs):
        ax.text(v + e + 0.012, y, f'{v:.3f}', va='center', fontsize=5.6)
    ax.axvline(0.5, ls='--', lw=0.7, color=C_POS)
    ax.set_yticks(ypos, names, fontsize=5.6)
    ax.set_xlim(0.45, 0.91)
    ax.set_ylim(-0.7, len(names) - 0.3)
    ax.set_xlabel('Test AUC (mean +/- SD, 5 seeds);  dashed = chance')
    ax.set_title('b | Aggregation / capacity / modality', loc='left', **PANEL)
    despine(ax)

    # ---- (c) internal test ROC ----
    ax = axes[2]
    short = {'image': 'Image', 'fusion': 'Fusion', 'clinical': 'Clinical'}
    for m in ['image', 'fusion', 'clinical']:
        c = MODEL_STYLE[m][0]
        for fc_ in FOLD_COL[m]:
            fpr, tpr, _ = roc_curve(yi, ip[fc_].values)
            ax.plot(fpr, tpr, color=c, alpha=0.15, lw=0.6)
        fpr, tpr, _ = roc_curve(yi, ip[INT_COL[m]].values)
        a = roc_auc_score(yi, ip[INT_COL[m]].values)
        ax.plot(fpr, tpr, color=c, lw=1.5, label=f'{short[m]}: {a:.3f}')
    ax.plot([0, 1], [0, 1], ls='--', lw=0.7, color=GRAY)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1.02)
    ax.set_xlabel('1 - specificity')
    ax.set_ylabel('Sensitivity')
    ax.set_title('c | Internal test ROC', loc='left', **PANEL)
    ax.text(0.97, 0.30, 'n = 157\n23 events\nthin = single seeds',
            transform=ax.transAxes, ha='right', va='center', fontsize=5.4, color=GRAY)
    ax.legend(loc='lower right', frameon=False, fontsize=5.9)
    despine(ax)

    fig.subplots_adjust(wspace=0.46, bottom=0.215, top=0.90)
    save(fig, 'Fig2_internal_development')


# ============================================================
# Figure 3 — external validation (core result)
# ============================================================
def fig3():
    fig, axes = plt.subplots(2, 2, figsize=(7.3, 5.9))
    ci_int = {m: boot_ci_auc(yi, ip[INT_COL[m]].values) for m in INT_COL}

    # ---- (a) forest: internal vs external ----
    ax = axes[0, 0]
    ylabels = []
    for i, m in enumerate(['image', 'fusion', 'clinical']):
        c = MODEL_STYLE[m][0]
        d = res['delong_vs_internal'][m]
        e = ext_model(m)
        lo_i, hi_i = ci_int[m]
        ax.plot([d['internal_AUC'], e['AUC']], [i, i], ls=':', lw=0.9, color=c, zorder=1)
        ax.errorbar(d['internal_AUC'], i,
                    xerr=[[d['internal_AUC'] - lo_i], [hi_i - d['internal_AUC']]],
                    fmt='s', color=c, ms=4.8, elinewidth=0.9, capsize=2, zorder=3,
                    label='internal test' if i == 0 else None)
        ax.errorbar(e['AUC'], i,
                    xerr=[[e['AUC'] - e['AUC_CI95'][0]], [e['AUC_CI95'][1] - e['AUC']]],
                    fmt='o', mfc='white', mec=c, mew=1.0, color=c, ms=5.0,
                    elinewidth=0.9, capsize=2, zorder=4,
                    label='external holdout' if i == 0 else None)
        p = d['p']
        pstr = f'p = {p:.3f}' if p >= 0.001 else 'p < 0.001'
        ylabels.append(f'{MODEL_STYLE[m][1]}\nDeLong {pstr}' + ('  *' if p < 0.05 else ''))
    ax.axvline(0.5, ls='--', lw=0.7, color=GRAY)
    ax.set_yticks(range(3), ylabels, fontsize=6.0)
    for t, m in zip(ax.get_yticklabels(), ['image', 'fusion', 'clinical']):
        p = res['delong_vs_internal'][m]['p']
        if p < 0.05:
            t.set_color('#8B1A1A')
    ax.set_ylim(2.62, -0.72)          # reserve a blank band above the top row for the legend
    ax.set_xlim(0.30, 0.92)
    ax.set_xlabel('AUC (95% CI)')
    ax.set_title('a | Internal test vs external holdout', loc='left', **PANEL)
    ax.legend(loc='upper left', frameon=False, ncol=2, fontsize=5.9,
              bbox_to_anchor=(-0.02, 1.0), handletextpad=0.4, columnspacing=1.4)
    despine(ax)

    # ---- (b) score collapse ----
    ax = axes[0, 1]
    from scipy.stats import gaussian_kde
    s_int, s_ext = ip[INT_COL['image']].values, hp[EXT_COL['image']].values
    xs = np.linspace(0.28, 0.92, 400)
    peak = 0.0
    for s, y, ls, tag in [(s_int, yi, '-', 'internal'), (s_ext, ye, '--', 'external')]:
        for lab, col, yy in [('recurred', C_POS, 1), ('non-recurred', C_NEG, 0)]:
            k = gaussian_kde(s[y == yy])
            dens = k(xs)
            peak = max(peak, dens.max())
            ax.plot(xs, dens, ls=ls, color=col, lw=1.2)
    ax.set_ylim(0, peak * 1.42)
    ax.text(0.97, 0.97, 'solid = internal test\ndashed = external holdout',
            transform=ax.transAxes, fontsize=5.7, ha='right', va='top', color=GRAY)
    ax.text(0.03, 0.97, 'group-mean separation\ninternal   0.053\nexternal   0.000',
            transform=ax.transAxes, fontsize=5.7, ha='left', va='top', color=INK,
            bbox=dict(fc='#FFF8E1', ec='#D6B656', lw=0.6, boxstyle='round,pad=0.32'))
    ax.set_xlabel('Image model P(recurrence)')
    ax.set_ylabel('Density')
    ax.set_title('b | Score collapse on the holdout', loc='left', **PANEL)
    despine(ax)

    # ---- (c) external ROC ----
    ax = axes[1, 0]
    short = {'image': 'Image', 'fusion': 'Fusion', 'clinical': 'Clinical'}
    for m in ['image', 'fusion', 'clinical']:
        c = MODEL_STYLE[m][0]
        for fc_ in EXT_FOLD[m]:
            fpr, tpr, _ = roc_curve(ye, hp[fc_].values)
            ax.plot(fpr, tpr, color=c, alpha=0.15, lw=0.6)
        fpr, tpr, _ = roc_curve(ye, hp[EXT_COL[m]].values)
        e = ext_model(m)
        ax.plot(fpr, tpr, color=c, lw=1.5,
                label=f"{short[m]}: {e['AUC']:.3f} [{e['AUC_CI95'][0]:.2f}-{e['AUC_CI95'][1]:.2f}]")
    ax.plot([0, 1], [0, 1], ls='--', lw=0.7, color=GRAY)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1.02)
    ax.set_xlabel('1 - specificity')
    ax.set_ylabel('Sensitivity')
    ax.set_title('c | External holdout ROC', loc='left', **PANEL)
    ax.text(0.5, -0.255, 'n = 261 (29 events); thin traces = single seeds',
            transform=ax.transAxes, ha='center', fontsize=5.5, color=GRAY)
    ax.legend(loc='lower right', frameon=False, fontsize=5.9)
    despine(ax)

    # ---- (d) discriminative signal by cohort ----
    ax = axes[1, 1]
    ss = supp['score_stats']
    x = np.arange(3)
    sep_i = [ss[f'{m}_internal']['pos_mean'] - ss[f'{m}_internal']['neg_mean']
             for m in ['image', 'fusion', 'clinical']]
    sep_e = [ss[f'{m}_external']['pos_mean'] - ss[f'{m}_external']['neg_mean']
             for m in ['image', 'fusion', 'clinical']]
    cols = [MODEL_STYLE[m][0] for m in ['image', 'fusion', 'clinical']]
    ax.bar(x - 0.19, sep_i, 0.36, color=cols, edgecolor='white', lw=0.4, label='internal test')
    ax.bar(x + 0.19, sep_e, 0.36, color=cols, alpha=0.32, hatch='///',
           edgecolor='white', lw=0.4, label='external holdout')
    top = max(sep_i + sep_e)
    for xi, (a, b) in zip(x, zip(sep_i, sep_e)):
        ax.text(xi - 0.19, a + 0.003, f'{a:.3f}', ha='center', fontsize=5.7)
        ax.text(xi + 0.19, b + 0.003, f'{b:.3f}', ha='center', fontsize=5.7)
    ax.set_ylim(0, top * 1.34)
    ax.set_xticks(x, ['Image', 'Fusion', 'Clinical'], fontsize=6.3)
    ax.set_ylabel('Mean score separation\n(recurred - non-recurred)')
    ax.set_title('d | Discriminative signal by cohort', loc='left', **PANEL)
    ax.legend(frameon=False, loc='upper left', fontsize=5.9)
    despine(ax)

    fig.subplots_adjust(wspace=0.36, hspace=0.52, bottom=0.115, top=0.945)
    save(fig, 'Fig3_external_validation')


# ============================================================
# Figure 4 — signal attribution and four-quadrant closure
# ============================================================
def fig4():
    fig, axes = plt.subplots(2, 2, figsize=(7.3, 5.6))

    quads = [('Classification (AUC)', [0.7411, 0.7943, 0.7670], [0.5161, 0.6700, 0.6989]),
             ('Survival (C-index, DFI)', [0.5276, 0.6892, 0.7079], [0.5442, 0.6682, 0.6979])]
    cols = [MODEL_STYLE[m][0] for m in ['image', 'fusion', 'clinical']]

    for k, (ttl, v_in, v_ex) in enumerate(quads):
        ax = axes[0, k]
        x = np.arange(3)
        ax.bar(x - 0.19, v_in, 0.36, color=cols, edgecolor='white', lw=0.4, label='internal test')
        ax.bar(x + 0.19, v_ex, 0.36, color=cols, alpha=0.32, hatch='///',
               edgecolor='white', lw=0.4, label='external holdout')
        for xi, (a, b) in zip(x, zip(v_in, v_ex)):
            ax.text(xi - 0.19, a + 0.008, f'{a:.2f}', ha='center', fontsize=6.0, fontweight='bold')
            ax.text(xi + 0.19, b + 0.008, f'{b:.2f}', ha='center', fontsize=6.0)
        ax.axhline(0.5, ls='--', lw=0.7, color=C_POS)
        ax.set_ylim(0.40, 0.90)
        ax.set_xticks(x, ['Image', 'Fusion', 'Clinical'], fontsize=6.3)
        ax.set_ylabel('AUC / C-index')
        ax.set_xlabel('AUC / C-index (dashed = chance)')
        ax.set_title(f'{"ab"[k]} | {ttl}', loc='left', **PANEL)
        if k == 0:
            ax.legend(frameon=False, loc='upper left', fontsize=5.9)
        despine(ax)

    # ---- (c) C-index across paradigms, grouped ----
    ax = axes[1, 0]
    tA = {r['model']: r for r in tierA['results']['Test_only']['univariable']}
    groups = [
        ('post-hoc, internal', {'image': (tA['image_ens']['C'], tA['image_ens']['C_lo'], tA['image_ens']['C_hi']),
                                'fusion': (tA['fusion_ens']['C'], tA['fusion_ens']['C_lo'], tA['fusion_ens']['C_hi']),
                                'clinical': (tA['clinicalNMIL_ens']['C'], tA['clinicalNMIL_ens']['C_lo'], tA['clinicalNMIL_ens']['C_hi'])}),
        ('end-to-end, internal', {m: (phase1['summary'][f'exp900_cox_{m}']['C_mean'],
                                      phase1['summary'][f'exp900_cox_{m}']['C_mean'] - phase1['summary'][f'exp900_cox_{m}']['C_std'],
                                      phase1['summary'][f'exp900_cox_{m}']['C_mean'] + phase1['summary'][f'exp900_cox_{m}']['C_std'])
                                  for m in ['image', 'fusion', 'clinical']}),
        ('DFI, external', {m: (ext_model(m)['Cindex_DFI'], *ext_model(m)['Cindex_DFI_CI95']) for m in ['image', 'fusion', 'clinical']}),
        ('PFI, external', {m: (ext_model(m)['Cindex_PFI'], None, None) for m in ['image', 'fusion', 'clinical']}),
    ]
    offs = {'image': -0.24, 'fusion': 0.0, 'clinical': 0.24}
    for gi, (glab, dd) in enumerate(groups):
        for m in ['image', 'fusion', 'clinical']:
            c, lo, hi = dd[m]
            y = gi + offs[m]
            if lo is not None:
                ax.plot([lo, hi], [y, y], color=MODEL_STYLE[m][0], lw=1.0,
                        solid_capstyle='butt', zorder=2)
            ax.plot(c, y, 'o', color=MODEL_STYLE[m][0], ms=4.2,
                    mfc='white' if 'external' in glab else MODEL_STYLE[m][0],
                    mew=1.0, zorder=3,
                    label=MODEL_STYLE[m][1].split(' (')[0] if gi == 0 else None)
    ax.axvline(0.5, ls='--', lw=0.7, color=GRAY)
    ax.set_yticks(range(4), [g[0] for g in groups], fontsize=6.1)
    ax.set_ylim(3.6, -1.15)          # headroom above the first group for the legend
    ax.set_xlim(0.35, 0.87)
    ax.set_xlabel('Concordance index (95% CI)')
    ax.set_title('c | Survival signal across paradigms', loc='left', **PANEL)
    ax.legend(frameon=False, loc='upper left', fontsize=5.7, ncol=3,
              bbox_to_anchor=(-0.01, 1.0), handletextpad=0.4, columnspacing=1.1)
    despine(ax)

    # ---- (d) univariate HR forest (internal test) ----
    ax = axes[1, 1]
    order = ['fusion_ens', 'image_ens', 'clinicalNMIL_ens', 'logreg_clinical']
    lab_map = {'fusion_ens': 'Fusion', 'image_ens': 'Image',
               'clinicalNMIL_ens': 'Clinical (NMIL)', 'logreg_clinical': 'Clinical (logreg)'}
    col_map = {'fusion_ens': C_FUS, 'image_ens': C_IMG,
               'clinicalNMIL_ens': C_CLN, 'logreg_clinical': C_CLN}
    for i, key in enumerate(order):
        r = tA[key]
        ax.plot([r['HR_lo'], r['HR_hi']], [i, i], color=col_map[key], lw=1.0, zorder=2)
        ax.plot(r['HR'], i, 'o', color=col_map[key], ms=4.4, zorder=3)
        p = r['p']
        ax.text(3.52, i, f"p = {p:.3f}" if p >= 0.001 else 'p < 0.001',
                fontsize=5.7, va='center', ha='right',
                color='#8B1A1A' if p < 0.05 else GRAY)
    ax.axvline(1.0, ls='--', lw=0.7, color=GRAY)
    ax.set_yticks(range(len(order)), [lab_map[k] for k in order], fontsize=6.1)
    ax.set_ylim(3.42, -0.92)         # spread the four rows over the full panel height
    ax.set_xlim(0.5, 3.55)
    ax.set_xticks([1.0, 1.5, 2.0, 2.5, 3.0])
    ax.set_xlabel('HR per unit increase in model score (95% CI)')
    ax.set_title('d | Univariate Cox, internal test', loc='left', **PANEL)
    despine(ax)

    fig.text(0.5, 0.012,
             'After adjustment for stage, all image and fusion score effects vanish '
             '(fusion score HR 1.03, p = 0.90; stage HR 3.18, p = 0.002).',
             ha='center', fontsize=5.9, color='#8B1A1A')
    fig.subplots_adjust(wspace=0.30, hspace=0.46, bottom=0.105, top=0.945)
    save(fig, 'Fig4_signal_attribution')


if __name__ == '__main__':
    fig1()
    fig2()
    fig3()
    fig4()
    print('MAIN FIGURES DONE ->', FIGDIR)
