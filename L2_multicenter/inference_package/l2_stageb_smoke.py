"""Stage B 冒烟: 单例全流程 (SVS -> tiles -> embeddings -> scores) 与参考对比。"""
import os, sys, glob
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Windows 控制台安全输出
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

from l2_inference.pipeline import L2Pipeline, find_slides  # noqa: E402

SID = 'TCGA-A7-A26H'
SLIDE_DIR = r'F:\data\raw_slides_200test\a6be75f4-56a9-414e-aef4-41688edc3055'
CLIN_CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        'acceptance', 'stageb_smoke_clinical.csv')
WORK = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                    'acceptance', 'stageb_smoke_work')

REF_EMB = os.path.join(
    r'E:\work\HistoPrognostics-main\contrastive\data\embeddings_front_20x_phikon-v2',
    SID + '.npy')
REF_PRED = r'C:\Users\62549\.qoderworkcn\workspace\mr4nky7g2c887v1p\test_predictions_157.csv'
REF_TILES = os.path.join(r'K:\data\extracted_tiles_front_20x', SID)

COLS = {'image': 'linear_adam', 'fusion': 'clinical_adam',
        'clinical': 'clinical_only_auc'}


def main():
    print('slides in dir:', find_slides(SLIDE_DIR))
    pipe = L2Pipeline(work_dir=WORK, slides_dir=SLIDE_DIR,
                      clinical_csv=CLIN_CSV, device='auto', models='all')
    results_csv = pipe.run(skip_existing_results=True)

    res = pd.read_csv(results_csv)
    print('\n---- results.csv ----')
    print(res.to_string(index=False))
    row = res[res['SID'] == SID].iloc[0]

    # 1) tile 数对比
    n_ref_tiles = len([f for f in os.listdir(REF_TILES)
                       if f.lower().endswith(('.jpeg', '.jpg'))]) \
        if os.path.isdir(REF_TILES) else -1
    print('\n[tiles] mine=%s  ref=%s' % (row['n_tiles'], n_ref_tiles))

    # 2) 嵌入对比
    mine_emb = np.load(os.path.join(WORK, 'embeddings', SID + '.npy'))
    ref_emb = np.load(REF_EMB)
    print('[embed] mine shape=%s  ref shape=%s' % (mine_emb.shape, ref_emb.shape))
    if mine_emb.shape == ref_emb.shape:
        d = np.abs(mine_emb - ref_emb)
        print('[embed] max_abs_diff=%.3e  mean_abs_diff=%.3e'
              % (d.max(), d.mean()))
    else:
        print('[embed] shape 不一致 (tile 集合可能不同)')

    # 3) 分数对比
    ref = pd.read_csv(REF_PRED)
    rrow = ref[ref['SID'] == SID].iloc[0]
    tol = 1e-4
    all_ok = True
    print('\n[scores]  (tol=%.0e)' % tol)
    for tag, c in COLS.items():
        mine = row[f'{tag}_score']
        theirs = rrow[f'{c}_ensemble']
        dd = abs(mine - theirs)
        ok = dd < tol
        all_ok = all_ok and ok
        print('  %-9s mine=%.6f  ref=%.6f  diff=%.2e  %s'
              % (tag, mine, theirs, dd, 'OK' if ok else 'FAIL'))
    print('\nSTAGE B SMOKE 结果: %s' % ('PASS' if all_ok else 'CHECK'))


if __name__ == '__main__':
    main()
