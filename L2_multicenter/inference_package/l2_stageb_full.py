"""Stage B 全流程一致性验收 (10 例) — 从原始 SVS 重跑 tiling→嵌入→打分,
逐例与内部参考对比, 产出 Supplementary 容差表。

断点续跑: 已有 tiles/embeddings 的病例自动跳过对应阶段。
进度写入 acceptance/stageb_full_progress.json 供监控。
"""
import os, sys, json, time, glob, re
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

from l2_inference.tile_extract import TileExtractor            # noqa: E402
from l2_inference.embed_extract import (load_phikon_v2,        # noqa: E402
                                        extract_patient_embeddings,
                                        build_transform)
from l2_inference.scoring import MILScorer                     # noqa: E402
from l2_inference.pipeline import pick_device                  # noqa: E402
from l2_inference.clinical_coding import encode_row            # noqa: E402

ACC = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'acceptance')
WORK = os.path.join(ACC, 'stageb_full_work')
TILES = os.path.join(WORK, 'tiles')
EMBS = os.path.join(WORK, 'embeddings')
PROG = os.path.join(ACC, 'stageb_full_progress.json')

REF_EMB_DIR = r'E:\work\HistoPrognostics-main\contrastive\data\embeddings_front_20x_phikon-v2'
REF_TILES_DIR = r'K:\data\extracted_tiles_front_20x'
REF_PRED = r'C:\Users\62549\.qoderworkcn\workspace\mr4nky7g2c887v1p\test_predictions_157.csv'
REF_CLIN = r'K:\TCGA-BRCA\clinical_data_800.xlsx'
SLIDE_ROOTS = [r'F:\data\raw_slides', r'F:\data\raw_slides_200test']

COLS = {'image': 'linear_adam', 'fusion': 'clinical_adam',
        'clinical': 'clinical_only_auc'}
TOL = 1e-4


def set_prog(**kw):
    p = {}
    if os.path.exists(PROG):
        try:
            p = json.load(open(PROG, encoding='utf-8'))
        except Exception:
            p = {}
    p.update(kw)
    json.dump(p, open(PROG, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def resolve_slides(sids):
    pat = re.compile(r'(TCGA-[0-9A-Z]{2}-[0-9A-Z]{4})')
    index = {}
    for root in SLIDE_ROOTS:
        if not os.path.isdir(root):
            continue
        for p in glob.glob(os.path.join(root, '**', '*.svs'), recursive=True):
            m = pat.search(os.path.basename(p))
            if m:
                index.setdefault(m.group(1), []).append(p)
    out = {}
    for sid in sids:
        if sid in index:
            cands = sorted(index[sid], key=lambda q: (
                -('-01Z-' in q and 'DX1' in q), -('-01Z-' in q), q))
            out[sid] = cands[0]
    return out


def count_tiles(d):
    if not os.path.isdir(d):
        return -1
    return len([f for f in os.listdir(d) if f.lower().endswith(('.jpeg', '.jpg'))])


def main():
    t_start = time.time()
    os.makedirs(TILES, exist_ok=True)
    os.makedirs(EMBS, exist_ok=True)

    sel = pd.read_csv(os.path.join(ACC, 'stage_a_results.csv'))
    sids = list(dict.fromkeys(sel['SID'].tolist()))
    slides = resolve_slides(sids)
    missing = [s for s in sids if s not in slides]
    if missing:
        print('[WARN] 无 SVS 的病例:', missing)
    sids = [s for s in sids if s in slides]
    print(f'Stage B 全流程验收: {len(sids)} 例')

    device = pick_device('auto')
    print(f'设备: {device}')

    clin = pd.read_excel(REF_CLIN).set_index('patient_id', drop=False)
    ref_pred = pd.read_csv(REF_PRED).set_index('SID', drop=False)

    extractor = TileExtractor()
    transform = build_transform()
    phikon, _ = load_phikon_v2(device)
    scorer = MILScorer(device)

    rows = []
    set_prog(total=len(sids), done=0, running=True, started=time.strftime('%F %T'))
    for i, sid in enumerate(sids):
        t0 = time.time()
        svs = slides[sid]
        print(f'\n[{i+1}/{len(sids)}] {sid}', flush=True)

        # 1) tiles
        tile_dir = os.path.join(TILES, sid)
        n_tiles, _, tissue_ratio = extractor.extract(svs, tile_dir,
                                                     skip_existing=True)
        n_ref_tiles = count_tiles(os.path.join(REF_TILES_DIR, sid))
        print(f'  tiles mine={n_tiles} ref={n_ref_tiles}', flush=True)

        # 2) embeddings
        npy = os.path.join(EMBS, sid + '.npy')
        if os.path.exists(npy):
            mine_emb = np.load(npy)
        else:
            mine_emb, n_skip = extract_patient_embeddings(phikon, tile_dir,
                                                          device, 8, transform)
            np.save(npy, mine_emb)
        ref_emb = np.load(os.path.join(REF_EMB_DIR, sid + '.npy'))
        if mine_emb.shape == ref_emb.shape:
            emb_max = float(np.abs(mine_emb - ref_emb).max())
        else:
            emb_max = float('nan')
        print(f'  embed shape={mine_emb.shape} max_abs_diff={emb_max:.3e}', flush=True)

        # 3) scores
        clin_row = clin.loc[sid].to_dict() if sid in clin.index else None
        scores = scorer.score_case(embedding=mine_emb, clinical_row=clin_row)
        rrow = ref_pred.loc[sid]
        diffs = {}
        for tag, c in COLS.items():
            mine = scores[tag]['ensemble']
            theirs = float(rrow[f'{c}_ensemble'])
            diffs[tag] = abs(mine - theirs)
        print('  scores ' + ' '.join(f'{t}:{diffs[t]:.2e}' for t in COLS), flush=True)

        rows.append(dict(SID=sid, n_tiles_mine=n_tiles, n_tiles_ref=n_ref_tiles,
                         tiles_match=bool(n_tiles == n_ref_tiles),
                         emb_max_abs_diff=emb_max,
                         image_score=scores['image']['ensemble'],
                         fusion_score=scores['fusion']['ensemble'],
                         clinical_score=scores['clinical']['ensemble'],
                         image_diff=diffs['image'], fusion_diff=diffs['fusion'],
                         clinical_diff=diffs['clinical'],
                         all_ok=bool(n_tiles == n_ref_tiles and
                                     emb_max < TOL and
                                     all(d < TOL for d in diffs.values())),
                         seconds=round(time.time() - t0, 1)))
        set_prog(done=i + 1, current=sid,
                 elapsed_min=round((time.time() - t_start) / 60, 1))

    df = pd.DataFrame(rows)
    out_csv = os.path.join(ACC, 'stageb_full_results.csv')
    df.to_csv(out_csv, index=False)
    n_ok = int(df['all_ok'].sum())
    set_prog(running=False, finished=time.strftime('%F %T'),
             pass_count=n_ok, total=len(df),
             elapsed_min=round((time.time() - t_start) / 60, 1))
    print('\n==== Stage B 全流程验收 ====')
    print(df.to_string(index=False))
    print(f'\n通过: {n_ok}/{len(df)} (容差 {TOL:.0e})')
    print(f'结果: {out_csv}')


if __name__ == '__main__':
    main()
