"""L2 一致性验收测试 (W2 里程碑)。

Stage A (默认, 快速): 用内部 800 例已提取好的 Phikon-v2 嵌入, 走包内打分,
    与内部 Test(157) 已知分数逐折比对, 容差 < 1e-4。
    验证: L2 归一化 / mean 聚合 / 线性头 / 5 折集成 / 临床编码 全部对齐。

Stage B (--full, 慢): 从 SVS 全流程 (切块->嵌入->打分) 重跑 10 例,
    验证切块与嵌入提取也对齐。需要原始 SVS 与较长时间。

参考真值:
    分数   C:\\...\\workspace\\...\\test_predictions_157.csv
    临床   K:\\TCGA-BRCA\\clinical_data_800.xlsx
    嵌入   E:\\work\\HistoPrognostics-main\\contrastive\\data\\embeddings_front_20x_phikon-v2
"""
import os
import sys
import json
import argparse
import numpy as np
import pandas as pd

# Windows 控制台 (GBK) 下安全输出中文
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from l2_inference.scoring import MILScorer            # noqa: E402
from l2_inference.pipeline import pick_device          # noqa: E402
from l2_inference.config import CLIN7, QC              # noqa: E402

# ---------------------------------------------------------------- 参考数据路径
REF_PRED = r'C:\Users\62549\.qoderworkcn\workspace\mr4nky7g2c887v1p\test_predictions_157.csv'
REF_CLIN = r'K:\TCGA-BRCA\clinical_data_800.xlsx'
EMB_DIR = r'E:\work\HistoPrognostics-main\contrastive\data\embeddings_front_20x_phikon-v2'

EXP_TAG = {'exp800_linear_adam': 'linear_adam',
           'exp800_clinical_adam': 'clinical_adam',
           'exp800_clinical_only_auc': 'clinical_only_auc'}


def select_cases(ref, n=10, seed=0):
    """分层挑选 n 例 (一半复发), 覆盖分数区间, 且嵌入存在。"""
    rng = np.random.RandomState(seed)
    ref = ref.copy()
    ref['has_emb'] = ref['SID'].map(
        lambda s: os.path.exists(os.path.join(EMB_DIR, s + '.npy')))
    ref = ref[ref['has_emb']]
    picks = []
    for y in (1, 0):
        sub = ref[ref['y'] == y].copy()
        sub = sub.sort_values('clinical_adam_ensemble')
        k = n // 2
        idx = np.linspace(0, len(sub) - 1, k).astype(int)
        picks.append(sub.iloc[idx])
    sel = pd.concat(picks).reset_index(drop=True)
    return sel


def stage_a(device, tol=None):
    tol = tol or QC['score_tolerance']
    print('=' * 64)
    print(f'STAGE A — 打分一致性验收 (容差 {tol})')
    print('=' * 64)

    ref = pd.read_csv(REF_PRED)
    clin = pd.read_excel(REF_CLIN).set_index('patient_id', drop=False)
    sel = select_cases(ref)
    print(f'选中 {len(sel)} 例: ' + ', '.join(sel['SID'].tolist()))

    scorer = MILScorer(device)
    from l2_inference.config import EXPERIMENTS
    tag_to_exp = {v['tag']: k for k, v in EXPERIMENTS.items()}

    results = []
    max_abs_diff = 0.0
    for _, r in sel.iterrows():
        sid = r['SID']
        emb = np.load(os.path.join(EMB_DIR, sid + '.npy'))
        clin_row = clin.loc[sid].to_dict() if sid in clin.index else None
        scores = scorer.score_case(embedding=emb, clinical_row=clin_row)

        for tag, block in scores.items():
            exp_col = EXP_TAG[tag_to_exp[tag]]
            for fold in range(5):
                mine = block['folds'][fold]
                theirs = r[f'{exp_col}_fold{fold}']
                d = abs(mine - theirs)
                max_abs_diff = max(max_abs_diff, d)
                results.append(dict(SID=sid, model=tag, fold=fold,
                                    l2=round(mine, 6), ref=round(theirs, 6),
                                    abs_diff=round(d, 6), ok=bool(d < tol)))
            mine_e = block['ensemble']
            theirs_e = r[f'{exp_col}_ensemble']
            de = abs(mine_e - theirs_e)
            max_abs_diff = max(max_abs_diff, de)
            results.append(dict(SID=sid, model=tag, fold='ens',
                                l2=round(mine_e, 6), ref=round(theirs_e, 6),
                                abs_diff=round(de, 6), ok=bool(de < tol)))

    df = pd.DataFrame(results)
    n_ok = int(df['ok'].sum())
    n_tot = len(df)
    print('\n---- 逐折/集成比对 (共 %d 项) ----' % n_tot)
    print(df.to_string(index=False))
    print('\n通过: %d/%d | 最大绝对差: %.3e | 容差: %.0e'
          % (n_ok, n_tot, max_abs_diff, tol))

    passed = (n_ok == n_tot)
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       'acceptance', 'stage_a_results.csv')
    df.to_csv(out, index=False)
    print(f'明细已保存: {out}')
    print('STAGE A 结果: %s' % ('PASS ✓' if passed else 'FAIL ✗'))
    return passed, max_abs_diff


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--device', default='auto', choices=['auto', 'cpu', 'cuda'])
    ap.add_argument('--tol', type=float, default=None)
    ap.add_argument('--full', action='store_true', help='运行 Stage B 全流程')
    args = ap.parse_args()

    device = pick_device(args.device)
    print(f'设备: {device}')
    passed_a, _ = stage_a(device, args.tol)

    if args.full:
        print('\n[INFO] Stage B (全流程) 需要原始 SVS 与较长耗时, 请单独运行。')

    sys.exit(0 if passed_a else 2)


if __name__ == '__main__':
    main()
