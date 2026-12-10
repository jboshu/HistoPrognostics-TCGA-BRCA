# -*- coding: utf-8 -*-
"""Run the frozen L2 inference package on DICOM slides via the adapter, without modifying it.

The package was accepted against SVS inputs, so it is left byte-identical here; instead the two
entry points that assume a TIFF file (validate_wsi_file, TileExtractor.open_wsi) are patched at
runtime. This is the same trick used for the acceptance run, applied to a different reader.

USAGE
  python run_dicom_pipeline.py --patient 01BR027 --out F:\\cptac_out
  python run_dicom_pipeline.py --all-usable --out F:\\cptac_out     # 24 QC-passing cases
"""
import argparse
import json
import os
import sys
import time

ROOT = r'E:\work\HistoPrognostics-main'
sys.path.insert(0, os.path.join(ROOT, '_workspace'))
sys.path.insert(0, os.path.join(ROOT, r'L2_multicenter\inference_package'))

from dicom_adapter import DicomSlide, is_dicom_wsi          # noqa: E402
import l2_inference.tile_extract as te                       # noqa: E402

_orig_open = te.TileExtractor.open_wsi
_orig_validate = te.validate_wsi_file


def _patched_validate(wsi_path, min_size=1 * 1024 * 1024):
    if is_dicom_wsi(wsi_path):
        return True, 'DICOM series'
    return _orig_validate(wsi_path, min_size)


def _patched_open(self, wsi_path):
    if is_dicom_wsi(wsi_path):
        return DicomSlide(wsi_path)
    return _orig_open(self, wsi_path)


te.validate_wsi_file = _patched_validate
te.TileExtractor.open_wsi = _patched_open


def run_one(slide_dir, out_root):
    sid = os.path.basename(slide_dir)
    out = os.path.join(out_root, sid)
    os.makedirs(out, exist_ok=True)
    ex = te.TileExtractor()
    t0 = time.time()
    res = ex.extract(slide_dir, out)          # returns (tile_count, coords, ...)
    el = time.time() - t0
    n = res[0] if isinstance(res, (tuple, list)) else int(res)
    return dict(slide=sid, ok=n > 0, msg=f'{n} tiles', tiles=int(n), seconds=round(el, 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dcm-root', default=r'K:\TCGA-BRCA\cptac_brca\dcm')
    ap.add_argument('--out', default=r'F:\cptac_out')
    ap.add_argument('--patient', default=None)
    ap.add_argument('--all-usable', action='store_true')
    ap.add_argument('--limit', type=int, default=None)
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    if a.patient:
        dirs = [os.path.join(a.dcm_root, d) for d in os.listdir(a.dcm_root)
                if d.startswith(a.patient)]
    else:
        qc = json.load(open(os.path.join(ROOT, r'_workspace\cptac_tissue_qc.json'), encoding='utf-8'))
        keep = [r['dir'] for r in qc if r['nonwhite'] >= 5]
        dirs = [os.path.join(a.dcm_root, d) for d in keep]
    if a.limit:
        dirs = dirs[:a.limit]
    print(f'extracting tiles for {len(dirs)} slides -> {a.out}', flush=True)

    rows = []
    for i, d in enumerate(dirs, 1):
        try:
            r = run_one(d, a.out)
            rows.append(r)
            print(f"  [{i}/{len(dirs)}] {r['slide'][:24]:24s} ok={r['ok']} tiles={r['tiles']:6d} "
                  f"{r['seconds']:6.1f}s  {r['msg'][:60]}", flush=True)
        except Exception as e:
            rows.append(dict(slide=os.path.basename(d), ok=False, msg=f'{type(e).__name__}: {e}', tiles=0))
            print(f'  [{i}/{len(dirs)}] {os.path.basename(d)[:24]:24s} FAIL {type(e).__name__} {str(e)[:70]}', flush=True)

    p = os.path.join(a.out, 'tile_extract_summary.json')
    json.dump(rows, open(p, 'w', encoding='utf-8'), indent=1)
    okn = sum(1 for r in rows if r['ok'])
    tot = sum(r['tiles'] for r in rows)
    print(f'\ndone: {okn}/{len(rows)} ok, {tot} tiles total -> {p}')


if __name__ == '__main__':
    main()
