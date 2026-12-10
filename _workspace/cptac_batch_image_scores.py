# -*- coding: utf-8 -*-
"""Batch image-arm scoring for the 190 selected CPTAC cases, incremental and resumable.

Runs alongside the download: a case is processed as soon as its DICOM series is complete
(no .part files and the expected instance count present), so tiles, embeddings and scores are
mostly finished by the time the last slide lands.

Only the image arm is computed — that is the arm carrying the paper's central claim (image
features do not transport), and it needs no clinical variables. The fusion/clinical arms can be
added later once the CPTAC clinical table is assembled.

USAGE
  python cptac_batch_image_scores.py                 # process whatever is ready, repeat as needed
  python cptac_batch_image_scores.py --loop          # keep polling until all cases are done
"""
import argparse
import json
import os
import sys
import time

import numpy as np
import torch

ROOT = r'E:\work\HistoPrognostics-main'
sys.path.insert(0, os.path.join(ROOT, '_workspace'))
sys.path.insert(0, os.path.join(ROOT, r'L2_multicenter\inference_package'))

from dicom_adapter import DicomSlide, is_dicom_wsi          # noqa: E402
import l2_inference.tile_extract as te                       # noqa: E402
from l2_inference.config import EXPERIMENTS                  # noqa: E402
from l2_inference.embed_extract import load_phikon_v2, extract_patient_embeddings  # noqa: E402
from l2_inference.scoring import MILScorer                   # noqa: E402

_orig_open = te.TileExtractor.open_wsi
_orig_validate = te.validate_wsi_file
te.validate_wsi_file = lambda p, min_size=1 * 1024 * 1024: (
    (True, 'DICOM series') if is_dicom_wsi(p) else _orig_validate(p, min_size))
te.TileExtractor.open_wsi = lambda self, p: (
    DicomSlide(p) if is_dicom_wsi(p) else _orig_open(self, p))

DCM_ROOT = r'K:\TCGA-BRCA\cptac_brca\dcm_selected'
TILE_ROOT = r'K:\TCGA-BRCA\cptac_brca\tiles_sel'
OUT_CSV = os.path.join(ROOT, r'_workspace\cptac_image_scores.csv')
MANIFEST_SEL = r'K:\TCGA-BRCA\cptac_preview3\manifest_selected.csv'
IMAGE_ONLY = {k: v for k, v in EXPERIMENTS.items() if k == 'exp800_linear_adam'}


def expected_counts():
    """case dirname -> expected instance count, so a half-downloaded series is never scored.

    Without this the batch scores a series whose level-0 instance has not landed yet: it still
    produces a number, but from a fraction of the tiles (we saw 25-238 instead of thousands).
    """
    import pandas as pd
    if not os.path.isfile(MANIFEST_SEL):
        return {}
    m = pd.read_csv(MANIFEST_SEL)
    m['dirname'] = m['PatientID'].astype(str) + '_' + m['crdc_series_uuid'].astype(str).str[:8]
    return dict(zip(m['dirname'], m['instanceCount'].astype(int)))


def ready_cases():
    """Case dirs whose series look complete (no .part, instance count matches the manifest)."""
    exp = expected_counts()
    out = []
    if not os.path.isdir(DCM_ROOT):
        return out
    for d in sorted(os.listdir(DCM_ROOT)):
        p = os.path.join(DCM_ROOT, d)
        if not os.path.isdir(p):
            continue
        fs = os.listdir(p)
        if any(f.endswith('.part') for f in fs):
            continue
        n = len([f for f in fs if f.lower().endswith('.dcm')])
        want = exp.get(d)
        if want is not None:
            if n < want:
                continue                       # still downloading this series
        elif exp:
            continue                           # not in the current selection — stale dir, skip
        elif n < 4:
            continue
        out.append((d, p, n))
    return out


def already_done():
    if not os.path.isfile(OUT_CSV):
        return set()
    import pandas as pd
    try:
        return set(pd.read_csv(OUT_CSV)['case'].astype(str))
    except Exception:
        return set()


def append_row(row):
    import pandas as pd
    df = pd.DataFrame([row])
    header = not os.path.isfile(OUT_CSV)
    df.to_csv(OUT_CSV, mode='a', header=header, index=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--loop', action='store_true')
    ap.add_argument('--interval', type=int, default=600)
    ap.add_argument('--max-per-run', type=int, default=1000)
    a = ap.parse_args()

    dev = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    model, _ = load_phikon_v2(dev)
    scorer = MILScorer(dev, experiments=IMAGE_ONLY)
    ex = te.TileExtractor()

    while True:
        done = already_done()
        todo = [c for c in ready_cases() if c[0] not in done][:a.max_per_run]
        if not todo:
            print(f'[batch] nothing to do ({len(done)} already scored)', flush=True)
        for i, (cid, path, ninst) in enumerate(todo, 1):
            t0 = time.time()
            tdir = os.path.join(TILE_ROOT, cid)
            try:
                res = ex.extract(path, tdir)
                n = res[0] if isinstance(res, (tuple, list)) else int(res)
                if not n:
                    append_row(dict(case=cid, tiles=0, score=None, note='no tiles'))
                    print(f'  [{i}/{len(todo)}] {cid:24s} 0 tiles', flush=True)
                    continue
                emb, skipped = extract_patient_embeddings(model, tdir, dev)
                out = scorer.score_case(embedding=emb)
                arm = out.get('image', out)
                score = arm.get('ensemble') if isinstance(arm, dict) else arm
                fold_sd = float(np.std(arm.get('folds', [score]))) if isinstance(arm, dict) else np.nan
                append_row(dict(case=cid, tiles=int(emb.shape[0]), score=float(score),
                                fold_sd=fold_sd, skipped=int(skipped),
                                seconds=round(time.time() - t0, 1), note='ok'))
                print(f'  [{i}/{len(todo)}] {cid:24s} tiles={emb.shape[0]:6d} '
                      f'score={score:.4f} (sd {fold_sd:.3f}) {time.time()-t0:5.1f}s', flush=True)
            except Exception as e:
                append_row(dict(case=cid, tiles=0, score=None,
                                note=f'{type(e).__name__}: {str(e)[:80]}'))
                print(f'  [{i}/{len(todo)}] {cid:24s} FAIL {type(e).__name__} {str(e)[:70]}', flush=True)
        if not a.loop:
            break
        remaining = [c for c in ready_cases() if c[0] not in already_done()]
        if not remaining:
            # distinguish "download still in flight" from "everything done": mid-transfer dirs
            # hold .part files, so a quiet batch with .part present just means wait longer
            pending = False
            if os.path.isdir(DCM_ROOT):
                for d in os.listdir(DCM_ROOT):
                    p = os.path.join(DCM_ROOT, d)
                    if os.path.isdir(p) and any(f.endswith('.part') for f in os.listdir(p)):
                        pending = True
                        break
            if not pending:
                print('[batch] all cases scored and download finished; exiting', flush=True)
                break
            print(f'[batch] download still in flight, sleeping {a.interval}s', flush=True)
            time.sleep(a.interval)
            continue
        print(f'[batch] {len(remaining)} still pending, sleeping {a.interval}s', flush=True)
        time.sleep(a.interval)

    os._exit(0)   # ROCm hangs on interpreter teardown


if __name__ == '__main__':
    main()
