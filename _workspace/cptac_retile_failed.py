# -*- coding: utf-8 -*-
"""Re-extract tiles for the CPTAC cases that produced zero tiles.

Root cause of the zero-tile cases (54 of 190): these are 40x scans (mpp 0.2501). Their lowest
pyramid level has a total pixel matrix that is not an exact multiple of the 256 px tile size
(3960x3012 -> 15.5 x 11.8 tiles). wsidicom returns an all-white image for such a level, so the
pipeline's Otsu tissue mask saw a blank thumbnail and concluded there was no tissue. Decoding
the same level's frames with pydicom gives real tissue, which is why dicom_adapter now rebuilds
that level itself and derives objective-power from mpp instead of assuming 20x.

This script reuses run_dicom_pipeline.run_one so the extraction path is identical to the one
already validated; it only changes which cases are visited and clears stale output first.
"""
import json
import os
import shutil
import sys
import time

import pandas as pd

WS = r'E:\work\HistoPrognostics-main\_workspace'
sys.path.insert(0, WS)
sys.path.insert(0, r'E:\work\HistoPrognostics-main\L2_multicenter\inference_package')

import run_dicom_pipeline as rdp          # noqa: E402  (applies the DICOM monkey patches)

DCM_ROOT = r'K:\TCGA-BRCA\cptac_brca\dcm_selected'
TILE_ROOT = r'K:\TCGA-BRCA\cptac_brca\tiles_sel'
SCORES = os.path.join(WS, 'cptac_image_scores.csv')
OUT = os.path.join(WS, 'cptac_retile_results.json')


def main():
    s = pd.read_csv(SCORES)
    bad = s[s.score.isna()]['case'].astype(str).tolist()
    print(f'zero-tile cases to retile: {len(bad)}', flush=True)

    rows = []
    t_start = time.time()
    for i, case in enumerate(bad, 1):
        d = os.path.join(DCM_ROOT, case)
        if not os.path.isdir(d):
            print(f'[{i}/{len(bad)}] {case} MISSING', flush=True)
            continue
        out = os.path.join(TILE_ROOT, case)
        if os.path.isdir(out):
            shutil.rmtree(out, ignore_errors=True)      # stale/empty dir would be reused
        try:
            r = rdp.run_one(d, TILE_ROOT)
            print(f'[{i}/{len(bad)}] {case:26s} tiles={r["tiles"]:6d}  {r["seconds"]:6.1f}s  '
                  f'elapsed {time.time()-t_start:.0f}s', flush=True)
            rows.append(dict(case=case, tiles=r['tiles'], seconds=r['seconds'], ok=r['ok']))
        except Exception as e:
            print(f'[{i}/{len(bad)}] {case:26s} FAIL {type(e).__name__} {str(e)[:80]}', flush=True)
            rows.append(dict(case=case, tiles=0, ok=False, error=f'{type(e).__name__}: {e}'))

    json.dump(rows, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    ok = [r for r in rows if r['tiles'] > 0]
    print(f'\nrecovered {len(ok)}/{len(rows)} cases, total {sum(r["tiles"] for r in ok)} tiles')
    print('wrote', OUT)


if __name__ == '__main__':
    main()
