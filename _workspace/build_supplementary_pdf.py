"""Build the Supplementary Information PDF: notes text first, then figure pages.

npj requires supplementary material as ONE file. reportlab is unavailable in this environment, so
the text is laid out with matplotlib's PdfPages (plain, single column, A4) and then merged with the
vector figure PDFs via pypdf.
"""
import os
import re
import textwrap

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from pypdf import PdfWriter, PdfReader

MD = r'E:\work\HistoPrognostics-main\_workspace\04_manuscript.md'
FIGS = r'E:\work\HistoPrognostics-main\_workspace\figures'
TMP_TEXT = r'E:\work\HistoPrognostics-main\npj Digital Medicine\_si_text.pdf'
OUT = r'E:\work\HistoPrognostics-main\npj Digital Medicine\Supplementary_Information.pdf'

TITLE = ('Supplementary Information\n'
         'Endpoint-specific transport failure of histology-based recurrence prediction '
         'in breast cancer')

FIG_ORDER = ['ED1_cohort_flow', 'ED2_fold_level_cv', 'ED3_external_KM_DFI',
             'ED4_sensitivity_a1nf', 'ED5_calibration', 'FigS1_cptac_cross_consortium']


def collect_text():
    md = open(MD, encoding='utf-8').read()
    notes = md.split('## Supplementary notes')[1] if '## Supplementary notes' in md else ''
    # strip trailing sections that may follow
    notes = notes.split('\n---\n')[0]
    lines = []
    for raw in notes.splitlines():
        s = raw.strip()
        if not s:
            lines.append('')
            continue
        s = re.sub(r'^- \*\*(.+?)\*\*\s*', r'\1 ', s)      # "- **S1.**" -> "S1."
        s = re.sub(r'\*\*|`', '', s)                        # drop md emphasis and code ticks
        lines.append(s)
    return lines


def paginate(lines, width=98, max_lines=52):
    pages, cur = [], []
    for ln in lines:
        wrapped = textwrap.wrap(ln, width=width) or ['']
        for w in wrapped:
            cur.append(w)
            if len(cur) >= max_lines:
                pages.append(cur); cur = []
    if cur:
        pages.append(cur)
    return pages


def make_text_pdf(lines):
    pages = paginate(lines)
    with PdfPages(TMP_TEXT) as pdf:
        # cover
        fig = plt.figure(figsize=(8.27, 11.69))
        fig.text(0.08, 0.86, TITLE, fontsize=13, fontweight='bold', va='top', wrap=True)
        fig.text(0.08, 0.62,
                 'This file accompanies the manuscript. It contains the supplementary notes\n'
                 '(S1-S9) followed by the supplementary and extended-data figures.\n\n'
                 'All figure panels are vector PDF. Numerical values in these notes are the\n'
                 'values reported in the manuscript; where a value was recomputed after\n'
                 'review, the recomputed value is given.',
                 fontsize=9.5, va='top', linespacing=1.5)
        pdf.savefig(fig); plt.close(fig)
        # body pages
        for i, pg in enumerate(pages):
            fig = plt.figure(figsize=(8.27, 11.69))
            fig.text(0.08, 0.955, 'Supplementary Notes', fontsize=11, fontweight='bold', va='top')
            fig.text(0.08, 0.925, '\n'.join(pg), fontsize=8.2, va='top',
                     family='DejaVu Sans Mono', linespacing=1.45)
            fig.text(0.5, 0.03, f'S{i+1} / {len(pages)}', fontsize=7.5, ha='center', color='0.4')
            pdf.savefig(fig); plt.close(fig)
    return len(pages)


def merge(n_text_pages):
    w = PdfWriter()
    for pg in PdfReader(TMP_TEXT).pages:
        w.add_page(pg)
    for stem in FIG_ORDER:
        p = os.path.join(FIGS, f'{stem}.pdf')
        if os.path.exists(p):
            for pg in PdfReader(p).pages:
                w.add_page(pg)
    with open(OUT, 'wb') as f:
        w.write(f)
    total = len(PdfReader(OUT).pages)
    os.remove(TMP_TEXT)
    return total


if __name__ == '__main__':
    lines = collect_text()
    print(f'text lines: {len(lines)}')
    n = make_text_pdf(lines)
    print(f'text pages: {n}')
    total = merge(n)
    print(f'Supplementary_Information.pdf: {total} pages, {os.path.getsize(OUT)//1024} KB')
