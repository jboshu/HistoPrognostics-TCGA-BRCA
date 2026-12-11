"""Positive-control experiment: can the frozen pipeline predict ER/PR/HER2/stage from H&E?

The manuscript's claim is that the image arm fails on *recurrence*. A reviewer's first objection is
"maybe the pipeline never learned anything". This tests that directly: same pooled Phikon-v2
embeddings, same recipe family (mean-pool -> linear head), different endpoints that H&E is known to
encode (receptor status, histological grade, stage).

Interpretation rule (fixed in advance, to avoid post-hoc spin):
  AUC >= 0.75 on at least two receptor endpoints -> the representation carries real phenotype;
      the recurrence failure is endpoint-specific.
  AUC ~ 0.5 everywhere -> the pipeline is the problem; every negative claim must be softened.
"""
import json

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

EMB = r'E:\work\HistoPrognostics-main\_workspace\tss_experiment\pooled_embeddings.npz'
CLIN = r'K:\TCGA-BRCA\clinical_data_800.xlsx'
OUT = r'E:\work\HistoPrognostics-main\_workspace\positive_control_results.json'

SEEDS = (0, 1, 2, 3, 4)
N_SPLITS = 5


def load():
    z = np.load(EMB, allow_pickle=True)
    X, ids = z['X'], z['ids'].astype(str)
    emb = pd.DataFrame(X, index=ids)
    c = pd.read_excel(CLIN)
    c['pid'] = c['patient_id'].astype(str)
    c = c.drop_duplicates('pid').set_index('pid')
    return emb, c


def make_targets(c):
    t = {}
    er = c['ER_status'].astype(str).str.strip().str.lower()
    t['ER'] = er.map({'positive': 1, 'negative': 0})
    pr = c['PR_status'].astype(str).str.strip().str.lower()
    t['PR'] = pr.map({'positive': 1, 'negative': 0})
    # HER2: positive vs negative; equivocal/indeterminate excluded (they are not a binary truth)
    h = c['HER2_status'].astype(str).str.strip().str.lower()
    t['HER2'] = h.map({'positive': 1, 'negative': 0})
    return t


def evaluate(X, y, label):
    y = np.asarray(y)
    mask = ~pd.isna(y)
    Xv, yv = X[mask], y[mask].astype(int)
    if len(np.unique(yv)) < 2 or min(np.bincount(yv)) < N_SPLITS:
        return None
    aucs = []
    for seed in SEEDS:
        skf = StratifiedKFold(n_splits=N_SPLITS, shuffle=True, random_state=seed)
        oof = np.zeros(len(yv))
        for tr, te in skf.split(Xv, yv):
            clf = make_pipeline(StandardScaler(),
                                LogisticRegression(max_iter=2000, C=1.0, class_weight='balanced'))
            clf.fit(Xv[tr], yv[tr])
            oof[te] = clf.predict_proba(Xv[te])[:, 1]
        aucs.append(roc_auc_score(yv, oof))
    return dict(endpoint=label, n=int(len(yv)), positives=int(yv.sum()),
                auc_mean=float(np.mean(aucs)), auc_sd=float(np.std(aucs, ddof=1)),
                per_seed=[float(a) for a in aucs])


def main():
    emb, clin = load()
    common = emb.index.intersection(clin.index)
    print(f'embeddings: {len(emb)} | clinical: {len(clin)} | matched: {len(common)}')
    X = emb.loc[common].values.astype(np.float32)
    clin = clin.loc[common]

    targets = make_targets(clin)
    results = []
    for name, y in targets.items():
        r = evaluate(X, y.values, name)
        if r:
            results.append(r)
            print(f'  {name:5s} n={r["n"]:3d} pos={r["positives"]:3d}  AUC = {r["auc_mean"]:.3f} ± {r["auc_sd"]:.3f}')

    # a deliberately hard control: recurrence in the same cohort, same recipe
    lab = clin['recurrence'].astype(str).str.strip().str.lower()
    yrec = lab.map({'yes': 1, 'no': 0})
    r = evaluate(X, yrec.values, 'recurrence(linear probe)')
    if r:
        results.append(r)
        print(f'  recurrence n={r["n"]:3d} pos={r["positives"]:3d}  AUC = {r["auc_mean"]:.3f} ± {r["auc_sd"]:.3f}')

    strong = [x for x in results if x['endpoint'] in ('ER', 'PR', 'HER2') and x['auc_mean'] >= 0.75]
    verdict = ('representation carries phenotype; recurrence failure is endpoint-specific'
               if len(strong) >= 2 else
               'representation is weak on receptor endpoints; soften all negative claims')

    out = dict(seeds=list(SEEDS), n_splits=N_SPLITS,
               note='mean-pooled Phikon-v2 CLS (1024-d), StandardScaler + L2 logistic, class_weight=balanced',
               results=results, verdict=verdict)
    json.dump(out, open(OUT, 'w', encoding='utf-8'), indent=2)
    print(f'\nverdict: {verdict}')
    print('wrote', OUT)


if __name__ == '__main__':
    main()
