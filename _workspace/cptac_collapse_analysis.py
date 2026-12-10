"""CPTAC-BRCA: label-free mechanistic diagnostics of the frozen image head.

Why there is no AUC here
------------------------
CPTAC-BRCA has no public recurrence endpoint. PDC's FollowUp records for its breast cases
carry `progression_or_recurrence`, `days_to_progression` and `days_to_recurrence` all null,
and GDC's `days_to_last_follow_up` / `vital_status` are likewise null. Only `days_to_follow_up`
is populated, which gives censoring times with zero events - a survival endpoint that cannot
be estimated. So we cannot compute AUC or a C-index for this cohort, and we do not pretend to.

What can still be tested (and is the paper's actual mechanism claim)
-------------------------------------------------------------------
The manuscript's mechanistic statement is that the image model's outputs *collapse*: near-zero
score variance and no association with the dominant clinical covariate (stage). Neither of those
needs a recurrence label. So this script asks, in a different consortium:

  1. Is the score distribution degenerate (small SD, narrow range) like the TCGA holdouts?
  2. Does the score carry stage information? (compare Spearman rho against TCGA's ~0.01)
  3. Does it track receptor status (ER/PR/HER2), which a morphology model might pick up?

A third-consortium collapse consistent with the TCGA result is supportive evidence for the
mechanism - it is NOT an external validation of discrimination, and must not be reported as one.
"""
import json
import os

import numpy as np
import pandas as pd
from scipy import stats

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.join(ROOT, '_workspace')

CPTAC_SCORES = os.path.join(WS, 'cptac_image_scores.csv')
CPTAC_CLIN = os.path.join(WS, 'cptac_clinical_clin7.csv')
OUT_JSON = os.path.join(WS, 'cptac_collapse_analysis.json')

TCGA_SOURCES = {
    'internal test (n=157)': ('C:/Users/62549/.qoderworkcn/workspace/mr4nky7g2c887v1p/test_predictions_157.csv',
                              'linear_adam_ensemble'),
    'L1 random holdout': (os.path.join(ROOT, 'L1_holdout', 'holdout_predictions.csv'), 'image_ensemble'),
    'TSS cross-site pooled': (os.path.join(WS, 'tss_experiment', 'tss_oof_predictions.csv'), 'score_image'),
}

STAGE_ORD = {'Stage I': 1, 'Stage II': 2, 'Stage III': 3, 'Stage IV': 4}


def load_tcga():
    out = {}
    for name, (path, col) in TCGA_SOURCES.items():
        if not os.path.isfile(path):
            print(f'  [skip] {name}: {path} not found')
            continue
        d = pd.read_csv(path)
        if col not in d.columns:
            print(f'  [skip] {name}: column {col} missing')
            continue
        out[name] = d[col].dropna().values
    return out


def main():
    if not os.path.isfile(CPTAC_SCORES):
        raise SystemExit(f'no CPTAC scores yet: {CPTAC_SCORES}')
    s = pd.read_csv(CPTAC_SCORES)
    print('CPTAC score rows:', len(s), '| columns:', list(s.columns))
    col = 'image_score' if 'image_score' in s.columns else [c for c in s.columns if 'score' in c][0]
    s = s.rename(columns={col: 'score'})
    # case ids look like '03BR013_349b8efd' -> patient '03BR013'
    s['patient_id'] = s['case'].astype(str).str.split('_').str[0]
    s = s.dropna(subset=['score'])
    print(f'CPTAC scored cases: {len(s)}  (tiles: median {s.tiles.median():.0f}, '
          f'range {s.tiles.min():.0f}-{s.tiles.max():.0f})')

    res = {'cptac': {}, 'tcga': {}, 'tests': {}}
    res['cptac']['n'] = int(len(s))
    res['cptac']['score_mean'] = float(s.score.mean())
    res['cptac']['score_sd'] = float(s.score.std(ddof=1))
    res['cptac']['score_range'] = [float(s.score.min()), float(s.score.max())]
    res['cptac']['tiles_median'] = float(s.tiles.median())

    tcga = load_tcga()
    print('\n--- score spread, CPTAC vs TCGA layers ---')
    print(f'  {"layer":26s} {"n":>5s} {"mean":>7s} {"SD":>7s} {"SD ratio vs CPTAC":>20s}')
    print(f'  {"CPTAC-BRCA (this work)":26s} {len(s):5d} {s.score.mean():7.4f} '
          f'{s.score.std(ddof=1):7.4f} {"1.00":>20s}')
    for name, v in tcga.items():
        ratio = s.score.std(ddof=1) / np.std(v, ddof=1) if np.std(v, ddof=1) > 0 else np.nan
        print(f'  {name:26s} {len(v):5d} {np.mean(v):7.4f} {np.std(v, ddof=1):7.4f} {ratio:20.2f}')
        res['tcga'][name] = dict(n=int(len(v)), mean=float(np.mean(v)),
                                 sd=float(np.std(v, ddof=1)))
        ks = stats.ks_2samp(s.score.values, v)
        res['tests'][f'KS CPTAC vs {name}'] = dict(statistic=float(ks.statistic),
                                                   p=float(ks.pvalue))
        print(f'      KS vs CPTAC: D={ks.statistic:.3f}, p={ks.pvalue:.3g}')

    # ---- magnification stratification (mandatory: TCGA is 20x, CPTAC is 71% 40x) ----
    # Phikon-v2 was trained at 20x; a 256 px tile covers ~128 um there but only ~64 um at 40x.
    # Mixing the two would report a pooled mean/SD that describes neither subgroup.
    mpp_path = os.path.join(WS, 'cptac_mpp.csv')
    if os.path.isfile(mpp_path):
        mp = pd.read_csv(mpp_path)
        s2 = s.copy()
        s2['patient_id'] = s2['case'].astype(str).str.split('_').str[0]
        s2 = s2.merge(mp, left_on='case', right_on='case', how='left')
        s2['objective'] = (10.0 / s2['mpp_um']).round(0)
        print('\n--- magnification strata (TCGA development data is 20x / 0.50 um/px) ---')
        print(f'  {"stratum":16s} {"n":>5s} {"mean":>7s} {"SD":>7s} {"range":>22s}')
        res['cptac']['strata'] = {}
        for obj, grp in s2.dropna(subset=['objective']).groupby('objective'):
            v = grp['score'].dropna().values
            if len(v) < 3:
                continue
            lab = f'{int(obj)}x ({grp.mpp_um.iloc[0]:.4f} um/px)'
            print(f'  {lab:16s} {len(v):5d} {np.mean(v):7.4f} {np.std(v, ddof=1):7.4f} '
                  f'{f"{v.min():.4f}-{v.max():.4f}":>22s}')
            res['cptac']['strata'][lab] = dict(n=int(len(v)), mean=float(np.mean(v)),
                                               sd=float(np.std(v, ddof=1)))
            for name, tv in tcga.items():
                ks = stats.ks_2samp(v, tv)
                if name.startswith('internal test'):
                    res['tests'][f'KS {lab} vs {name}'] = dict(statistic=float(ks.statistic),
                                                               p=float(ks.pvalue))
                    print(f'      KS vs {name}: D={ks.statistic:.3f}, p={ks.pvalue:.3g}')
        # the 20x stratum is the one comparable to the TCGA-trained model
        v20 = s2[s2.objective == 20]['score'].dropna().values
        if len(v20) >= 5:
            print(f'\n  20x stratum is the scale-matched comparison set (n={len(v20)})')
            res['cptac']['matched_scale_20x'] = dict(
                n=int(len(v20)), mean=float(np.mean(v20)), sd=float(np.std(v20, ddof=1)))
        s2.to_csv(os.path.join(WS, 'cptac_scores_with_mpp.csv'), index=False)

    # ---- stage association: the key "does it carry stage info" test ----
    if os.path.isfile(CPTAC_CLIN):
        c = pd.read_csv(CPTAC_CLIN)
        m = s.merge(c, on='patient_id', how='inner')
        m['stage_ord'] = m['Stage'].map(STAGE_ORD)
        sub = m.dropna(subset=['stage_ord'])
        print(f'\n--- stage association (merged with clinical) ---')
        print(f'  scored cases with clinical: {len(m)} | with ordinal stage: {len(sub)}')
        if len(sub) >= 10:
            rho, p = stats.spearmanr(sub.score, sub.stage_ord)
            print(f'  CPTAC  Spearman(score, stage) = {rho:+.3f}  (p={p:.3f}, n={len(sub)})')
            res['tests']['CPTAC spearman score vs stage'] = dict(
                rho=float(rho), p=float(p), n=int(len(sub)))
            print('  TCGA   reference rho ~ +0.01 (manuscript: scores carry no stage information)')
            by = sub.groupby('Stage')['score'].agg(['count', 'mean', 'std']).round(4)
            print(by.to_string())
            res['cptac']['stage_groups'] = by.reset_index().to_dict('records')
        for rec in ['ER_status', 'PR_status', 'HER2_status']:
            if rec in m.columns:
                a = m[m[rec] == 'Positive']['score'].dropna()
                b = m[m[rec] == 'Negative']['score'].dropna()
                if len(a) >= 5 and len(b) >= 5:
                    u = stats.mannwhitneyu(a, b, alternative='two-sided')
                    print(f'  score vs {rec:12s}: pos n={len(a)} mean {a.mean():.4f} | '
                          f'neg n={len(b)} mean {b.mean():.4f} | MWU p={u.pvalue:.3f}')
                    res['tests'][f'CPTAC score vs {rec}'] = dict(
                        n_pos=int(len(a)), n_neg=int(len(b)),
                        mean_pos=float(a.mean()), mean_neg=float(b.mean()),
                        p=float(u.pvalue))
        m.to_csv(os.path.join(WS, 'cptac_scores_with_clinical.csv'), index=False)
        print('  wrote cptac_scores_with_clinical.csv')

    # ---- confound check: could the collapse simply reflect low tile counts? ----
    # CPTAC slides yield far fewer tiles than TCGA (median ~900 vs ~14,000). Fewer tiles
    # means a noisier mean-pooled embedding, so a reviewer can legitimately ask whether the
    # narrow score spread is an artefact of sparse tissue rather than model collapse. If tile
    # count drove the spread, score SD should RISE with tile count.
    print('\n--- confound check: score spread vs tile count ---')
    rho_t, p_t = stats.spearmanr(s.tiles, s.score)
    print(f'  Spearman(tiles, score) = {rho_t:+.3f} (p={p_t:.3f}, n={len(s)})')
    res['tests']['CPTAC spearman tiles vs score'] = dict(rho=float(rho_t), p=float(p_t),
                                                         n=int(len(s)))
    bins = [(0, 500), (500, 1500), (1500, 10 ** 9)]
    for lo, hi in bins:
        sub = s[(s.tiles >= lo) & (s.tiles < hi)]
        if len(sub) >= 3:
            lab = f'tiles {lo}-{hi if hi < 10**9 else "inf"}'
            print(f'  {lab:20s} n={len(sub):3d}  score mean {sub.score.mean():.4f}  '
                  f'SD {sub.score.std(ddof=1):.4f}  range {sub.score.min():.4f}-{sub.score.max():.4f}')
            res['cptac'].setdefault('tile_strata', {})[lab] = dict(
                n=int(len(sub)), mean=float(sub.score.mean()),
                sd=float(sub.score.std(ddof=1)) if len(sub) > 1 else None)
    # a spread comparison restricted to well-populated slides is the honest version
    rich = s[s.tiles >= s.tiles.median()]
    if len(rich) >= 5:
        print(f'  half with most tiles (n={len(rich)}, median tiles {rich.tiles.median():.0f}): '
              f'score SD {rich.score.std(ddof=1):.4f}')
        res['cptac']['upper_half_sd'] = float(rich.score.std(ddof=1))

    json.dump(res, open(OUT_JSON, 'w', encoding='utf-8'), indent=2, ensure_ascii=False)
    print('\nwrote', OUT_JSON)


if __name__ == '__main__':
    main()
