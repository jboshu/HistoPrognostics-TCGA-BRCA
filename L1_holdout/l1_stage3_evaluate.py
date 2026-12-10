"""L1 Stage 3 — 在 262 例独立 holdout 上推理 + 外部验证评估。

加载内部 800 例训好的 3 组 × 5 折 checkpoint (不重训), 对 holdout 做推理,
计算:
  * 二分类 AUC (XML 复发标签) + 95% bootstrap CI
  * time-to-event C-index (Liu DFI / PFI) + bootstrap CI
  * Kaplan-Meier 高/低风险分层 + log-rank
  * 与内部 Test 集 (157 例) 的非配对 DeLong 比较
输出 predictions CSV / results JSON / KM 图。

前置: Stage2 已完成 (嵌入存在)。
"""
import sys, os, json
sys.path.insert(0, r'E:\work\HistoPrognostics-main\mil')
import numpy as np
import pandas as pd
import torch
from sklearn.metrics import roc_auc_score
from scipy import stats
from lifelines.utils import concordance_index
from lifelines import KaplanMeierFitter
from lifelines.statistics import logrank_test

from datasets_nmil import NMILDataset, NMILDataGenerator

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

torch.cuda.empty_cache()
RNG = np.random.default_rng(42)

# ---------------------------------------------------------------- paths
WS      = r'E:\work\HistoPrognostics-main\L1_holdout'
DIR_IMG = r'K:\data\extracted_tiles_holdout_20x'
EMBED   = r'E:\work\HistoPrognostics-main\contrastive\data\embeddings_holdout_20x_phikon-v2'
SPLIT   = os.path.join(WS, 'patient_set_split_holdout.xlsx')
CLIN    = os.path.join(WS, 'clinical_data_holdout.xlsx')
RESULTS = r'K:\TCGA-BRCA\mil\results_800'
INT_PRED= r'C:\Users\62549\.qoderworkcn\workspace\mr4nky7g2c887v1p\test_predictions_157.csv'
CLASSES = ['No_Recurrence', 'Recurrence']
CLIN7   = ['Age', 'Gender', 'ER_status', 'PR_status', 'HER2_status', 'Stage', 'Grade']

EXPERIMENTS = {
    'exp800_linear_adam':       dict(only_images=True,  only_clinical=False,
                                      clinical=['Age', 'Gender', 'ER_status'],
                                      tag='image'),
    'exp800_clinical_adam':     dict(only_images=False, only_clinical=False,
                                      clinical=CLIN7, tag='fusion'),
    'exp800_clinical_only_auc': dict(only_images=False, only_clinical=True,
                                      clinical=CLIN7, tag='clinical'),
}


def set_prog(**kw):
    pf = os.path.join(WS, 'l1_progress.json')
    p = {}
    if os.path.exists(pf):
        try:
            p = json.load(open(pf, encoding='utf-8'))
        except Exception:
            p = {}
    p.update(kw)
    json.dump(p, open(pf, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def log(m):
    print(m, flush=True)


# ---------------------------------------------------------------- DeLong (单样本方差 + 非配对比较)
def compute_midrank(x):
    J = np.argsort(x); Z = x[J]; N = len(x)
    T = np.zeros(N)
    i = 0
    while i < N:
        j = i
        while j < N and Z[j] == Z[i]:
            j += 1
        T[i:j] = 0.5 * (i + j - 1) + 1
        i = j
    T2 = np.empty(N); T2[J] = T
    return T2


def delong_auc_var(y, pred):
    """返回 (auc, var)。"""
    y = np.asarray(y); pred = np.asarray(pred)
    order = (-y).argsort()
    ps = pred[order][None, :]
    m = int(y.sum()); n = len(y) - m
    tz = compute_midrank(ps[0])
    # DeLong AUC = (正样本秩和 - m(m+1)/2) / (m*n); 原式漏除了 n
    a0 = (tz[:m].sum() - m * (m + 1.0) / 2.0) / (m * n)
    # placement values
    tx = compute_midrank(ps[0, :m]); ty = compute_midrank(ps[0, m:])
    v01 = (tz[:m] - tx) / n
    v10 = 1.0 - (tz[m:] - ty) / m
    var = np.var(v01, ddof=1) / m + np.var(v10, ddof=1) / n
    return a0, var


def unpaired_delong(y1, p1, y2, p2):
    """两组独立样本 AUC 的 DeLong 检验。"""
    a1, v1 = delong_auc_var(y1, p1)
    a2, v2 = delong_auc_var(y2, p2)
    se = np.sqrt(v1 + v2)
    z = (a1 - a2) / se if se > 0 else 0.0
    pval = 2 * (1 - stats.norm.cdf(abs(z)))
    return a1, a2, z, pval


def bootstrap_auc(y, pred, n=2000):
    aucs = []
    y = np.asarray(y); pred = np.asarray(pred)
    npos = int(y.sum())
    for _ in range(n):
        idx = RNG.integers(0, len(y), len(y))
        if len(np.unique(y[idx])) < 2:
            continue
        aucs.append(roc_auc_score(y[idx], pred[idx]))
    return float(np.percentile(aucs, 2.5)), float(np.percentile(aucs, 97.5))


def bootstrap_cindex(time, score, event, n=1000):
    cs = []
    time = np.asarray(time); event = np.asarray(event); score = np.asarray(score)
    for _ in range(n):
        idx = RNG.integers(0, len(time), len(time))
        if event[idx].sum() < 2:
            continue
        try:
            cs.append(concordance_index(time[idx], score[idx], event[idx]))
        except Exception:
            pass
    return float(np.percentile(cs, 2.5)), float(np.percentile(cs, 97.5))


# ---------------------------------------------------------------- inference
def extract_experiment(name, cfg, wsi_list):
    ds = NMILDataset(DIR_IMG, EMBED, wsi_list, classes=CLASSES,
                     clinical_dataframe=CLIN, data_augmentation=False,
                     channel_first=True, only_images=cfg['only_images'],
                     only_clinical=cfg['only_clinical'],
                     clinical_parameters=cfg['clinical'], l2_normalize=True)
    sids = list(ds.bag_id)
    labels = np.array([ds._patient_labels.get(s, 0) for s in sids])
    P = np.zeros((5, len(sids)))
    for fold in range(5):
        wpath = os.path.join(RESULTS, name, f'{fold}_network_weights_best.pth')
        net = torch.load(wpath, weights_only=False)
        net.cuda().eval()
        gen = NMILDataGenerator(ds, batch_size=1, shuffle=False, max_instances=1000000)
        with torch.no_grad():
            for i, (X, Y, cd, ri) in enumerate(gen):
                X = torch.tensor(X).cuda().float() if X is not None else None
                cd = torch.tensor(cd).cuda().float()
                ri = torch.tensor(ri).cuda().float()
                Yhat, _ = net(X, cd, ri)
                P[fold, i] = torch.softmax(Yhat, dim=0)[1].item()
                if i >= len(sids) - 1:
                    break
        del net
        torch.cuda.empty_cache()
    return sids, labels, P


# ---------------------------------------------------------------- main
def main():
    set_prog(stage3_running=True, stage3_done=False)
    wsi_df = pd.read_excel(SPLIT)
    wsi_list = wsi_df['WSI_OLD'].astype(str).tolist()
    clin = pd.read_excel(CLIN)
    clin_idx = clin.set_index('patient_id')

    log(f'holdout 请求 {len(wsi_list)} 例')
    preds, sids, labels = {}, None, None
    for name, cfg in EXPERIMENTS.items():
        log(f'\n推理 {name} ({cfg["tag"]}) ...')
        s, lab, P = extract_experiment(name, cfg, wsi_list)
        preds[name] = P
        if sids is None:
            sids, labels = s, lab
        log(f'  -> {len(s)} 例有嵌入/临床, 5 折完成')
    n = len(sids)
    log(f'\n共 {n} 例进入评估')

    # 有效复发标签 (排除 missing)
    rec = [clin_idx.loc[s, 'recurrence'] if s in clin_idx.index else 'missing'
           for s in sids]
    valid_lab = np.array([r in ('Yes', 'No') for r in rec])
    y_bin = np.array([1 if r == 'Yes' else 0 for r in rec])
    log(f'有效二分类标签: {valid_lab.sum()} (Yes={int(y_bin[valid_lab].sum())}, '
        f'No={int((valid_lab & (y_bin==0)).sum())})')

    # 生存终点 (对齐到 sids)
    def col(c):
        return np.array([pd.to_numeric(clin_idx.loc[s, c], errors='coerce')
                         if s in clin_idx.index else np.nan for s in sids], dtype=float)
    dfi_t, dfi_e = col('DFI.time'), col('DFI')
    pfi_t, pfi_e = col('PFI.time'), col('PFI')

    results = {'n_holdout_scored': n, 'n_valid_label': int(valid_lab.sum())}
    rows = []
    for name, cfg in EXPERIMENTS.items():
        tag = cfg['tag']
        ens = preds[name].mean(axis=0)
        res = {'model': tag}

        # --- 二分类 AUC ---
        if valid_lab.sum() > 5 and len(np.unique(y_bin[valid_lab])) == 2:
            auc = roc_auc_score(y_bin[valid_lab], ens[valid_lab])
            lo, hi = bootstrap_auc(y_bin[valid_lab], ens[valid_lab])
            res['AUC'] = round(auc, 4)
            res['AUC_CI95'] = [round(lo, 4), round(hi, 4)]

        # --- C-index (DFI / PFI): 高风险=短DFI, 故用 -ens ---
        m = ~np.isnan(dfi_t) & ~np.isnan(dfi_e) & (dfi_t > 0)
        if m.sum() > 10 and dfi_e[m].sum() >= 5:
            ci = concordance_index(dfi_t[m], -ens[m], dfi_e[m])
            clo, chi = bootstrap_cindex(dfi_t[m], -ens[m], dfi_e[m])
            res['Cindex_DFI'] = round(ci, 4)
            res['Cindex_DFI_CI95'] = [round(clo, 4), round(chi, 4)]
        mp = ~np.isnan(pfi_t) & ~np.isnan(pfi_e) & (pfi_t > 0)
        if mp.sum() > 10 and pfi_e[mp].sum() >= 5:
            ci = concordance_index(pfi_t[mp], -ens[mp], pfi_e[mp])
            res['Cindex_PFI'] = round(ci, 4)

        # --- KM log-rank (DFI) ---
        if m.sum() > 20 and dfi_e[m].sum() >= 5:
            thr = np.median(ens[m])
            hi_grp = ens[m] >= thr
            try:
                lr = logrank_test(dfi_t[m][hi_grp], dfi_t[m][~hi_grp],
                                  event_observed_A=dfi_e[m][hi_grp],
                                  event_observed_B=dfi_e[m][~hi_grp])
                res['KM_logrank_p_DFI'] = round(float(lr.p_value), 5)
            except Exception as e:
                res['KM_logrank_p_DFI'] = f'err:{e}'

        rows.append(res)
        log(f'  [{tag}] ' + json.dumps(res, ensure_ascii=False))

    results['models'] = rows

    # --- 与内部 Test 非配对 DeLong ---
    log('\n==== 与内部 Test(157) 非配对 DeLong ====')
    if os.path.exists(INT_PRED):
        ip = pd.read_csv(INT_PRED)
        y_int = ip['y'].values
        comp = {'image': 'linear_adam_ensemble',
                'fusion': 'clinical_adam_ensemble',
                'clinical': 'clinical_only_auc_ensemble'}
        delong = {}
        for tag, cname in comp.items():
            if cname not in ip.columns or tag not in {r['model'] for r in rows}:
                continue
            ext_ens = preds[[k for k, v in EXPERIMENTS.items()
                             if v['tag'] == tag][0]].mean(axis=0)
            m = valid_lab
            a_int, a_ext, z, pv = unpaired_delong(
                y_int, ip[cname].values, y_bin[m], ext_ens[m])
            delong[tag] = dict(internal_AUC=round(a_int, 4),
                               external_AUC=round(a_ext, 4),
                               z=round(float(z), 3), p=round(float(pv), 4))
            log(f'  {tag}: internal {a_int:.4f} vs external {a_ext:.4f} '
                f'(z={z:+.2f}, p={pv:.4f})')
        results['delong_vs_internal'] = delong

    # --- KM 图 (fusion 或 image) ---
    try:
        best_tag = 'fusion' if any(r['model'] == 'fusion' for r in rows) else 'image'
        best_name = [k for k, v in EXPERIMENTS.items() if v['tag'] == best_tag][0]
        ens = preds[best_name].mean(axis=0)
        m = ~np.isnan(dfi_t) & ~np.isnan(dfi_e) & (dfi_t > 0)
        thr = np.median(ens[m])
        fig, ax = plt.subplots(figsize=(6, 5))
        kmf = KaplanMeierFitter()
        for labl, mask in [('High risk', ens[m] >= thr), ('Low risk', ens[m] < thr)]:
            kmf.fit(dfi_t[m][mask], dfi_e[m][mask], label=f'{labl} (n={int(mask.sum())})')
            kmf.plot_survival_function(ax=ax)
        lr = logrank_test(dfi_t[m][ens[m] >= thr], dfi_t[m][ens[m] < thr],
                          event_observed_A=dfi_e[m][ens[m] >= thr],
                          event_observed_B=dfi_e[m][ens[m] < thr])
        ax.set_xlabel('DFI time (days)'); ax.set_ylabel('Disease-free probability')
        ax.set_title(f'Holdout KM by predicted risk ({best_tag}), log-rank p={lr.p_value:.4f}')
        fig.tight_layout()
        fig.savefig(os.path.join(WS, 'km_holdout_dfi.png'), dpi=150)
        plt.close(fig)
        log('KM 图已保存 km_holdout_dfi.png')
    except Exception as e:
        log(f'[WARN] KM 图失败: {e}')

    # --- 保存 predictions + results ---
    df = pd.DataFrame({'SID': sids, 'recurrence_label': rec, 'y_bin': y_bin,
                       'DFI.time': dfi_t, 'DFI': dfi_e, 'PFI.time': pfi_t, 'PFI': pfi_e})
    for name, cfg in EXPERIMENTS.items():
        df[f'{cfg["tag"]}_ensemble'] = preds[name].mean(axis=0)
        for f in range(5):
            df[f'{cfg["tag"]}_fold{f}'] = preds[name][f]
    df.to_csv(os.path.join(WS, 'holdout_predictions.csv'), index=False)
    json.dump(results, open(os.path.join(WS, 'l1_eval_results.json'), 'w',
                            encoding='utf-8'), ensure_ascii=False, indent=1)
    log('\n保存: holdout_predictions.csv, l1_eval_results.json')
    set_prog(stage3_running=False, stage3_done=True)
    log('\n==== Stage3 完成 ====')
    log(json.dumps(results, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
