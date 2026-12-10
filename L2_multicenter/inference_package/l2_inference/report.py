"""报告模块 — 全队列 results.csv + 每例 PDF 报告。

合规内置: 只输出每例一行的分数 + QC 摘要，不导出图像内容。
"""
import os
import time
import numpy as np
import pandas as pd

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

from .config import PACKAGE_NAME, VERSION

TAG_LABEL = {
    'image': 'Image (histology only)',
    'fusion': 'Fusion (histology + clinical)',
    'clinical': 'Clinical only',
}
TAG_COLOR = {'image': '#4878CF', 'fusion': '#EE854A', 'clinical': '#6ACC65'}


def results_to_csv(rows, out_csv):
    """rows: list of dict; 写全队列 CSV。"""
    cols = ['SID', 'slide', 'n_tiles', 'tissue_ratio',
            'image_score', 'fusion_score', 'clinical_score',
            'image_fold_std', 'fusion_fold_std', 'clinical_fold_std',
            'qc_flags', 'status', 'seconds']
    df = pd.DataFrame(rows)
    for c in cols:
        if c not in df.columns:
            df[c] = ''
    df = df[cols]
    df.to_csv(out_csv, index=False)
    return df


def case_pdf(row, out_pdf, ref=None):
    """单例 PDF 报告 (1 页)。"""
    fig = plt.figure(figsize=(8.5, 11))
    ax = fig.add_axes([0.08, 0.72, 0.84, 0.22])
    tags = [t for t in ('image', 'fusion', 'clinical')
            if row.get(f'{t}_score') not in (None, '')]
    xs = np.arange(len(tags))
    vals = [row[f'{t}_score'] for t in tags]
    errs = [row.get(f'{t}_fold_std', 0) or 0 for t in tags]
    ax.bar(xs, vals, 0.55, yerr=errs, capsize=4,
           color=[TAG_COLOR[t] for t in tags], alpha=0.9)
    ax.set_xticks(xs)
    ax.set_xticklabels([TAG_LABEL[t] for t in tags], fontsize=9)
    ax.set_ylabel('P(recurrence)  [5-fold ensemble]')
    ax.set_ylim(0, 1)
    for xi, v in zip(xs, vals):
        ax.text(xi, v + max(errs) + 0.02, f'{v:.3f}', ha='center', fontsize=9)
    ax.set_title('Recurrence risk scores', fontsize=11)

    fig.text(0.08, 0.66, f'Case: {row.get("SID", "?")}    Slide: {row.get("slide", "?")}',
             fontsize=10)
    qc_lines = [
        f'Tiles extracted: {row.get("n_tiles", "?")}',
        f'Tissue ratio (thumbnail): {row.get("tissue_ratio", "?")}',
        f'QC flags: {row.get("qc_flags") or "none"}',
        '',
        'Score interpretation (frozen external-validation model, 2026):',
        '  Scores are probabilities from 5-fold ensembles trained on 783 TCGA-BRCA',
        '  patients and frozen (no re-tuning). In independent external validation,',
        '  the clinical score carried the generalizable signal; histology-based',
        '  scores did not generalize beyond clinical variables.',
        '',
        'This report is for RESEARCH USE ONLY and is not a diagnostic device.',
    ]
    y = 0.62
    for line in qc_lines:
        fig.text(0.08, y, line, fontsize=9, family='monospace' if ':' in line else None)
        y -= 0.028

    fig.text(0.08, 0.06,
             f'{PACKAGE_NAME} v{VERSION} | generated {time.strftime("%Y-%m-%d %H:%M")}',
             fontsize=7, color='gray')
    with PdfPages(out_pdf) as pdf:
        pdf.savefig(fig)
    plt.close(fig)
