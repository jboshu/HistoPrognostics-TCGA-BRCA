# -*- coding: utf-8 -*-
"""Cross-site (TSS-held-out) validation arm for the TCGA-BRCA negative-result study.

Motivation: the manuscript's L1 holdout is patient-disjoint but drawn from the same TCGA-BRCA
consortium, so it shares scanner/staining provenance with the training set. Reviewers read that
as an internal holdout. Splitting by Tissue Source Site (the 'SS' in TCGA-SS-XXXX) holds out
whole contributing institutions instead, which is a strictly stronger generalization test that
needs no new data — only the cached Phikon-v2 embeddings.

Stage `pool`   : mean-pool the cached tile embeddings to one 1024-d vector per slide (37 GB read)
Stage `train`  : train image / fusion / clinical linear heads on a TSS-grouped split, 5 seeds

Protocol mirrors exp800_linear_adam (the final image model): L2-normalized mean-pooled
embedding, linear head, BCE-with-logits, balanced sampling, Adam (lr 1e-3, wd 0.01),
dropout 0.1, cosine annealing with warm restarts, early stopping on validation balanced accuracy.

USAGE
  python tss_experiment.py pool
  python tss_experiment.py train
"""
import argparse
import json
import os
import sys
import time

import numpy as np
import pandas as pd

ROOT = r'E:\work\HistoPrognostics-main'
EMB_DIR = os.path.join(ROOT, r'contrastive\data\embeddings_front_20x_phikon-v2')
CLINICAL = r'K:\TCGA-BRCA\clinical_data_800.xlsx'
SPLIT = r'K:\TCGA-BRCA\patient_set_split_800.xlsx'
OUT_DIR = os.path.join(ROOT, r'_workspace\tss_experiment')
CACHE = os.path.join(OUT_DIR, 'pooled_embeddings.npz')

sys.path.insert(0, os.path.join(ROOT, r'L2_multicenter\inference_package'))
from l2_inference.clinical_coding import encode_value  # noqa: E402

CLIN7 = ['Age', 'Gender', 'ER_status', 'PR_status', 'HER2_status', 'Stage', 'Grade']


# ----------------------------------------------------------------- pooling
def pool():
    os.makedirs(OUT_DIR, exist_ok=True)
    clin = pd.read_excel(CLINICAL)
    ids = clin['patient_id'].astype(str).tolist()
    X = np.zeros((len(ids), 1024), dtype=np.float32)
    missing, t0 = [], time.time()
    for i, pid in enumerate(ids):
        p = os.path.join(EMB_DIR, f'{pid}.npy')
        if not os.path.isfile(p):
            missing.append(pid)
            continue
        a = np.load(p, mmap_mode='r')
        v = np.asarray(a, dtype=np.float32).mean(axis=0)
        v /= (np.linalg.norm(v) + 1e-12)          # manuscript pipeline L2-normalizes after pooling
        X[i] = v
        if (i + 1) % 50 == 0:
            el = time.time() - t0
            print(f'  {i+1}/{len(ids)}  {el/60:.1f} min  eta {el/(i+1)*(len(ids)-i-1)/60:.1f} min',
                  flush=True)
    np.savez_compressed(CACHE, X=X, ids=np.array(ids))
    print(f'\npooled {len(ids) - len(missing)}/{len(ids)} -> {CACHE}  ({time.time()-t0:.1f}s)')
    if missing:
        print('missing embeddings:', missing)


# ----------------------------------------------------------------- helpers
def clinical_matrix(df):
    M = np.zeros((len(df), len(CLIN7)), dtype=np.float32)
    for i, (_, r) in enumerate(df.iterrows()):
        for j, p in enumerate(CLIN7):
            M[i, j] = encode_value(p, r.get(p))
    return M


def tss_split(clin, holdout_tss, val_frac=0.15, seed=0):
    """Hold out the named institutions entirely; split the remainder into train/val.

    The holdout is named explicitly rather than derived from site size: after dropping
    unlabeled patients D8 and A8 tie at 78 patients but differ sharply in recurrence rate
    (6.4% vs 16.7%), so a size-based rule silently picks whichever sorts first and can
    produce a pathologically low-event holdout.
    """
    d = clin.copy()
    d['tss'] = d['patient_id'].str.split('-').str[1]
    if isinstance(holdout_tss, str):
        holdout_tss = [holdout_tss]
    missing = [t for t in holdout_tss if t not in set(d['tss'])]
    if missing:
        raise ValueError(f'unknown TSS: {missing}')
    is_hold = d['tss'].isin(holdout_tss).values
    rng = np.random.default_rng(seed)
    idx_rest = np.where(~is_hold)[0]
    pos, neg = idx_rest[d['y'].values[idx_rest] == 1], idx_rest[d['y'].values[idx_rest] == 0]
    rng.shuffle(pos)
    rng.shuffle(neg)
    n_val = int(round(len(idx_rest) * val_frac))
    n_val_pos = max(1, int(round(len(pos) * val_frac)))
    val = np.concatenate([pos[:n_val_pos], neg[:max(0, n_val - n_val_pos)]])
    train = np.setdiff1d(idx_rest, val)
    ho = np.where(is_hold)[0]
    return train, val, ho, list(holdout_tss)


def bootstrap_auc(y, s, n=2000, seed=0):
    from sklearn.metrics import roc_auc_score
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        i = rng.integers(0, len(y), len(y))
        if len(np.unique(y[i])) < 2:
            continue
        out.append(roc_auc_score(y[i], s[i]))
    return np.percentile(out, [2.5, 97.5])


# ----------------------------------------------------------------- training
def train_arm(Xtr, ytr, Xva, yva, Xte, yte, seed, epochs=200, patience=30, lr=1e-3, wd=0.01):
    import torch
    import torch.nn as nn
    torch.manual_seed(seed)
    np.random.seed(seed)
    dev = 'cuda' if torch.cuda.is_available() else 'cpu'

    din = Xtr.shape[1]
    model = nn.Sequential(nn.Dropout(0.1), nn.Linear(din, 2)).to(dev)
    opt = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=wd)
    sched = torch.optim.lr_scheduler.CosineAnnealingWarmRestarts(opt, T_0=20, T_mult=2)
    lossf = nn.CrossEntropyLoss()

    Xtr_t = torch.tensor(Xtr, dtype=torch.float32, device=dev)
    ytr_t = torch.tensor(ytr, dtype=torch.long, device=dev)
    Xva_t = torch.tensor(Xva, dtype=torch.float32, device=dev)
    Xte_t = torch.tensor(Xte, dtype=torch.float32, device=dev)

    pos = np.where(ytr == 1)[0]
    neg = np.where(ytr == 0)[0]
    rng = np.random.default_rng(seed)
    best, best_state, bad = -1, None, 0
    for ep in range(epochs):
        model.train()
        n = min(len(pos), len(neg))
        sel = np.concatenate([rng.choice(pos, n, replace=False), rng.choice(neg, n, replace=False)])
        rng.shuffle(sel)
        opt.zero_grad()
        loss = lossf(model(Xtr_t[sel]), ytr_t[sel])
        loss.backward()
        opt.step()
        sched.step()
        model.eval()
        with torch.no_grad():
            pv = torch.softmax(model(Xva_t), 1)[:, 1].cpu().numpy()
        from sklearn.metrics import balanced_accuracy_score
        ba = balanced_accuracy_score(yva, (pv > 0.5).astype(int))
        if ba > best:
            best, bad = ba, 0
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
        else:
            bad += 1
            if bad >= patience and ep >= 100:
                break
    if best_state:
        model.load_state_dict(best_state)
    model.eval()
    with torch.no_grad():
        pte = torch.softmax(model(Xte_t), 1)[:, 1].cpu().numpy()
    return pte, best


def train(holdout_tss, seeds=(0, 1, 2, 3, 4), tag=None):
    from sklearn.metrics import roc_auc_score
    d = np.load(CACHE, allow_pickle=True)
    Xp, ids = d['X'], [str(x) for x in d['ids']]   # cache rows follow clinical_data_800 order
    clin = pd.read_excel(CLINICAL)
    clin['patient_id'] = clin['patient_id'].astype(str)
    assert ids == clin['patient_id'].tolist(), 'cache / clinical row order mismatch'

    lab = clin['recurrence'].astype(str).str.strip().str.lower()
    clin['y'] = lab.map({'yes': 1, 'no': 0})
    keep = clin['y'].notna().values                      # drop the unlabeled patients once,
    clin = clin[keep].reset_index(drop=True)             # then index the feature matrix the
    X_all = Xp[keep]                                     # same way so they cannot drift apart

    C = clinical_matrix(clin)
    y = clin['y'].values.astype(int)

    train_idx, val_idx, ho_idx, held = tss_split(clin, holdout_tss, seed=0)
    print(f'\nTSS holdout {held}:')
    print(f'  train   n={len(train_idx):3d} events={int(y[train_idx].sum())}')
    print(f'  val     n={len(val_idx):3d} events={int(y[val_idx].sum())}')
    print(f'  holdout n={len(ho_idx):3d} events={int(y[ho_idx].sum())} '
          f'(rate {y[ho_idx].mean()*100:.1f}%)')

    arms = {'image': X_all, 'fusion': np.hstack([X_all, C]), 'clinical': C}
    results, oof_preds = {}, {}
    for name, Xa in arms.items():
        aucs, probs = [], []
        for sd in seeds:
            p, _ = train_arm(Xa[train_idx], y[train_idx], Xa[val_idx], y[val_idx],
                             Xa[ho_idx], y[ho_idx], seed=sd)
            probs.append(p)
            if len(np.unique(y[ho_idx])) > 1:
                aucs.append(float(roc_auc_score(y[ho_idx], p)))
        P = np.mean(np.vstack(probs), axis=0)
        auc_ens = float(roc_auc_score(y[ho_idx], P))
        ci = bootstrap_auc(y[ho_idx], P)
        oof_preds[name] = [clin['patient_id'].values[ho_idx].tolist(),
                           y[ho_idx].tolist(), P.tolist()]
        results[name] = dict(seed_auc=aucs, mean=float(np.mean(aucs)),
                             std=float(np.std(aucs, ddof=1)) if len(aucs) > 1 else 0.0,
                             ensemble=auc_ens, ci95=[float(ci[0]), float(ci[1])],
                             score_std=float(np.std(P)),
                             group_sep=float(P[y[ho_idx] == 1].mean() - P[y[ho_idx] == 0].mean()))
        print(f'  {name:9s} AUC {results[name]["mean"]:.3f} +/- {results[name]["std"]:.3f} | '
              f'ens {auc_ens:.3f} [{ci[0]:.3f}-{ci[1]:.3f}] | '
              f'score_std {np.std(P):.3f} | sep {results[name]["group_sep"]:.3f}')

    out = dict(held_out_tss=held, n_holdout=len(ho_idx), events_holdout=int(y[ho_idx].sum()),
               recurrence_rate_holdout=float(y[ho_idx].mean()),
               n_train=len(train_idx), events_train=int(y[train_idx].sum()),
               models=results, seeds=list(seeds), oof=oof_preds)
    os.makedirs(OUT_DIR, exist_ok=True)
    p = os.path.join(OUT_DIR, f'tss_results_{tag or "_".join(held)}.json')
    json.dump(out, open(p, 'w', encoding='utf-8'), indent=2, ensure_ascii=False)
    print('  wrote', os.path.basename(p))
    return out


def loo(tss_list, seeds=(0, 1, 2, 3, 4)):
    """Leave-one-institution-out sweep.

    Each site is held out in turn. Beyond per-site AUC we accumulate the out-of-fold
    predictions, so every patient is scored exactly once by a model that never saw their
    institution. Pooling them into one ROC covers all 783 patients and is far more stable
    than any single site (which rests on 5-21 events).
    """
    rows, oof = [], {}
    for t in tss_list:
        f = os.path.join(OUT_DIR, f'tss_results_loo_{t}.json')
        r = train([t], seeds=seeds, tag=f'loo_{t}')
        for arm in ['image', 'fusion', 'clinical']:
            rows.append(dict(tss=t, n_holdout=r['n_holdout'], events=r['events_holdout'],
                             rate=round(r['recurrence_rate_holdout'] * 100, 1), arm=arm,
                             auc_mean=r['models'][arm]['mean'], auc_std=r['models'][arm]['std'],
                             auc_ens=r['models'][arm]['ensemble'],
                             ci_lo=r['models'][arm]['ci95'][0], ci_hi=r['models'][arm]['ci95'][1],
                             sep=r['models'][arm]['group_sep']))
        preds = json.load(open(f, encoding='utf-8')).get('oof')
        for arm, (pp_pid, yy, pp) in preds.items():
            oof.setdefault(arm, ([], [], []))
            oof[arm][0].extend(pp_pid)
            oof[arm][1].extend(yy)
            oof[arm][2].extend(pp)

    df = pd.DataFrame(rows)
    csv = os.path.join(OUT_DIR, 'tss_leave_one_out_summary.csv')
    df.to_csv(csv, index=False)
    print(f'\nwrote {csv}')

    from sklearn.metrics import roc_auc_score
    pooled = {}
    print('\n--- pooled leave-one-site-out predictions (all 783 patients, one score each) ---')
    for arm, (pid, yy, pp) in oof.items():
        yy, pp = np.array(yy), np.array(pp)
        a = roc_auc_score(yy, pp)
        ci = bootstrap_auc(yy, pp)
        pooled[arm] = dict(n=int(len(yy)), events=int(yy.sum()), auc=float(a),
                           ci95=[float(ci[0]), float(ci[1])],
                           score_std=float(np.std(pp)),
                           group_sep=float(pp[yy == 1].mean() - pp[yy == 0].mean()))
        print(f'  {arm:9s} n={len(yy)} events={int(yy.sum())}  AUC {a:.3f} '
              f'[{ci[0]:.3f}-{ci[1]:.3f}]  score_std {np.std(pp):.3f}  sep {pooled[arm]["group_sep"]:.3f}')
    # keep the per-patient OOF scores so survival endpoints can be analysed separately
    oof_df = pd.DataFrame({'patient_id': oof['image'][0],
                           'y': oof['image'][1],
                           'score_image': oof['image'][2],
                           'score_fusion': oof['fusion'][2],
                           'score_clinical': oof['clinical'][2]})
    oof_csv = os.path.join(OUT_DIR, 'tss_oof_predictions.csv')
    oof_df.to_csv(oof_csv, index=False)
    print('  wrote', os.path.basename(oof_csv), f'({len(oof_df)} rows)')
    json.dump(pooled, open(os.path.join(OUT_DIR, 'tss_pooled_loo.json'), 'w', encoding='utf-8'),
              indent=2, ensure_ascii=False)

    piv = df.pivot(index='tss', columns='arm', values='auc_ens').round(3)
    print('\nEnsemble AUC by held-out institution:')
    print(piv.to_string())
    return df


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('stage', choices=['pool', 'train', 'loo'])
    ap.add_argument('--tss', nargs='+', default=['BH', 'A2', 'A8'],
                    help='institution code(s) to hold out entirely')
    ap.add_argument('--loo-sites', nargs='+', default=['BH', 'A2', 'A8', 'D8', 'AR', 'B6'])
    a = ap.parse_args()
    if a.stage == 'pool':
        pool()
    elif a.stage == 'train':
        train(a.tss)
    else:
        loo(a.loo_sites)
