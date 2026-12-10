# -*- coding: utf-8 -*-
"""Survival endpoints on the cross-site (TSS-held-out) predictions.

The classification arm of the cross-site experiment is in tss_experiment.py. This script closes
the survival quadrant: it takes the pooled leave-one-site-out scores (one per patient, each
produced by a model that never saw that patient's institution) and evaluates them against the
Liu 2018 PanCanAtlas DFI / PFI endpoints, mirroring the Tier-A post-hoc protocol used for the
internal test set in the manuscript.

Reports Harrell's C-index with bootstrap CI, univariable and stage-adjusted Cox, and the same
numbers for the internal test set so the two validation layers sit side by side.
"""
import json
import os

import numpy as np
import pandas as pd
from lifelines import CoxPHFitter
from lifelines.utils import concordance_index

ROOT = r'E:\work\HistoPrognostics-main'
TSS = os.path.join(ROOT, r'_workspace\tss_experiment')
CLINICAL = r'K:\TCGA-BRCA\clinical_data_800.xlsx'
LIU = r'K:\TCGA-BRCA\mil\liu2018_brca_endpoints.csv'
OUT = os.path.join(TSS, 'tss_survival_results.json')
ARMS = ['image', 'fusion', 'clinical']
RNG = np.random.default_rng(0)


def boot_c(time, score, event, n=2000):
    """Bootstrap CI for Harrell's C.

    lifelines.concordance_index treats its second argument as *predicted survival time*
    (larger = longer survival), so a risk score must be negated or the C-index comes back
    mirrored around 0.5. Verified against CoxPHFitter.concordance_index_ (0.700 both ways).
    """
    out = []
    N = len(time)
    for _ in range(n):
        i = RNG.integers(0, N, N)
        if event[i].sum() < 2:
            continue
        out.append(concordance_index(time[i], -score[i], event[i]))
    return np.percentile(out, [2.5, 97.5])


def stage_num(s):
    m = {'Stage I': 1, 'Stage II': 2, 'Stage III': 3, 'Stage IV': 4}
    return m.get(str(s), np.nan)


def evaluate(df, label):
    """df needs: time, event, score_<arm>, and optionally stage."""
    res = {}
    print(f'\n=== {label} (n={len(df)}, {int(df["event"].sum())} events) ===')
    for arm in ARMS:
        s = df[f'score_{arm}'].values.astype(float)
        t = df['time'].values.astype(float)
        e = df['event'].values.astype(int)
        c = concordance_index(t, -s, e)
        ci = boot_c(t, s, e)
        row = dict(n=int(len(df)), events=int(e.sum()), c=float(c),
                   ci95=[float(ci[0]), float(ci[1])])
        # univariable Cox for HR + p (params_ is the log-HR; HR must be exponentiated)
        cph = CoxPHFitter()
        d = pd.DataFrame({'T': t, 'E': e, 'score': (s - s.mean()) / s.std()})
        cph.fit(d, 'T', 'E')
        row['HR'] = float(np.exp(cph.params_['score']))
        row['p'] = float(cph.summary.loc['score', 'p'])
        row['c_cox'] = float(cph.concordance_index_)
        if 'stage' in df and df['stage'].notna().sum() > len(df) * 0.8:
            d2 = d.copy()
            d2['stage'] = df['stage'].values
            d2 = d2[d2['stage'].notna()]
            cph2 = CoxPHFitter()
            cph2.fit(d2, 'T', 'E')
            row['HR_stageadj'] = float(np.exp(cph2.params_['score']))
            row['p_stageadj'] = float(cph2.summary.loc['score', 'p'])
            row['HR_stage'] = float(np.exp(cph2.params_['stage']))
            row['p_stage'] = float(cph2.summary.loc['stage', 'p'])
            row['n_stageadj'] = int(len(d2))
        res[arm] = row
        extra = ''
        if 'HR_stageadj' in row:
            extra = f" | stage-adj HR {row['HR_stageadj']:.2f} (p={row['p_stageadj']:.3f})"
        print(f"  {arm:9s} C = {c:.3f} [{ci[0]:.3f}-{ci[1]:.3f}]  "
              f"HR {row['HR']:.2f} (p={row['p']:.3f}){extra}")
    return res


def main():
    oof = pd.read_csv(os.path.join(TSS, 'tss_oof_predictions.csv'))
    clin = pd.read_excel(CLINICAL)[['patient_id', 'Stage']].copy()
    clin['patient_id'] = clin['patient_id'].astype(str)
    clin['stage'] = clin['Stage'].map(stage_num)

    liu = pd.read_csv(LIU)
    liu['patient_id'] = liu['bcr_patient_barcode'].astype(str)
    liu = liu[['patient_id', 'DFI.time', 'DFI', 'PFI.time', 'PFI', 'OS.time', 'OS']]

    m = oof.merge(clin, on='patient_id', how='left').merge(liu, on='patient_id', how='left')
    print(f'oof rows {len(oof)} -> merged {len(m)}')
    print(f"DFI available: {m['DFI.time'].notna().sum()} | PFI available: {m['PFI.time'].notna().sum()}")

    out = {'note': 'cross-site (TSS-held-out) post-hoc survival, pooled leave-one-site-out scores',
           'dfi': {}, 'pfi': {}}
    for ep, tcol, ecol in [('dfi', 'DFI.time', 'DFI'), ('pfi', 'PFI.time', 'PFI')]:
        d = m[m[tcol].notna() & m[ecol].notna()].copy()
        d['time'] = d[tcol].astype(float)
        d['event'] = d[ecol].astype(int)
        d = d[d['time'] > 0]
        out[ep] = evaluate(d, f'cross-site, {ep.upper()}')
        if ep == 'dfi':
            d.to_csv(os.path.join(TSS, 'tss_survival_dfi_table.csv'), index=False)

    # reference: internal test set, same endpoints (Tier-A post-hoc numbers from the manuscript)
    out['internal_test_reference'] = {
        'note': 'from surv_tierA_results_v2.json, Test_only univariable (n=152, 21 DFI events)',
        'image': {'c': 0.5276, 'p': 0.28}, 'fusion': {'c': 0.6892, 'p': 0.018},
        'clinical': {'c': 0.7079, 'p': 0.004},
        'stage_adjusted': {'fusion_HR': 1.03, 'fusion_p': 0.90, 'stage_HR': 3.18, 'stage_p': 0.002},
    }
    json.dump(out, open(OUT, 'w', encoding='utf-8'), indent=2, ensure_ascii=False)
    print('\nwrote', OUT)


if __name__ == '__main__':
    main()
