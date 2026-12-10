# -*- coding: utf-8 -*-
"""Pick the right slide per patient before committing to a full download.

Problem this solves: sampling patients by *largest* series systematically selects large scans whose
tumour occupies a small fraction — of 60 downloaded cases only 24 (40%) contained tissue at all
(non-white >= 5%). The fix is to preview every series cheaply first.

Every CPTAC-BRCA series stores its pyramid as a handful of DICOM instances, one per level; the
smallest instance is the lowest-resolution level (~1.5 MB vs up to 1 GB for level 0). Downloading
just that one file per series is enough to score tissue content, costing roughly 1 GB for the whole
collection instead of 120 GB.

STAGES
  preview   download the smallest instance of every series and score tissue content
  select    pick the best series per patient and emit a download list + manifest subset
  fetch     download the selected series in full (reuses cptac_idc_download.py)

USAGE
  python cptac_preview_select.py preview --out K:\\TCGA-BRCA\\cptac_preview --workers 24
  python cptac_preview_select.py select  --out K:\\TCGA-BRCA\\cptac_preview --min-tissue 10
  python cptac_preview_select.py fetch   --out K:\\TCGA-BRCA\\cptac_preview --dest K:\\TCGA-BRCA\\cptac_brca\\dcm --workers 128
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
import pandas as pd

BUCKET = 'https://idc-open-data.s3.amazonaws.com'
ROOT = r'E:\work\HistoPrognostics-main'
MANIFEST = os.path.join(ROOT, r'_workspace\cptac_idc_manifest.csv')


def _open(url, timeout=90):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    return urllib.request.urlopen(req, timeout=timeout)


def list_sizes(prefix):
    """Return [(size, key)] for one series prefix, ascending by size."""
    out = []
    token = None
    while True:
        url = f'{BUCKET}/?list-type=2&prefix={prefix}/&max-keys=1000'
        if token:
            url += f'&continuation-token={urllib.parse.quote(token)}'
        xml = _open(url).read().decode('utf-8', 'ignore')
        keys = re.findall(r'<Key>(.*?)</Key>', xml)
        sizes = [int(s) for s in re.findall(r'<Size>(\d+)</Size>', xml)]
        out += list(zip(sizes, keys))
        m = re.search(r'<NextContinuationToken>(.*?)</NextContinuationToken>', xml)
        if not m:
            break
        token = m.group(1)
    return sorted(out)


def read_header(key, nbytes=262144):
    """Read only the DICOM header via an HTTP Range request.

    Needed because the smallest object in a series is usually the LABEL or THUMBNAIL image, not a
    pyramid level — downloading it and scoring 'non-white fraction' reports ~100% for a black
    annotation overlay. ImageType separates them: VOLUME marks real pyramid levels.
    """
    import io
    import pydicom
    req = urllib.request.Request(f'{BUCKET}/{key}',
                                 headers={'User-Agent': 'Mozilla/5.0',
                                          'Range': f'bytes=0-{nbytes - 1}'})
    # note: urlopen(req) directly — _open() would rebuild the Request and drop the Range header
    with urllib.request.urlopen(req, timeout=90) as r:
        head = r.read()
    ds = pydicom.dcmread(io.BytesIO(head), stop_before_pixels=True, force=True)
    it = getattr(ds, 'ImageType', None) or []
    return dict(image_type=[str(x) for x in it],
                frames=int(getattr(ds, 'NumberOfFrames', 1) or 1),
                rows=int(ds.Rows), cols=int(ds.Columns),
                tpm_cols=int(getattr(ds, 'TotalPixelMatrixColumns', 0) or 0),
                tpm_rows=int(getattr(ds, 'TotalPixelMatrixRows', 0) or 0))


def pick_volume_level(items):
    """Choose the coarsest real pyramid level: VOLUME with the fewest frames."""
    best = None
    for size, key in items:
        try:
            m = read_header(key)
        except Exception:
            continue
        if 'VOLUME' in m['image_type']:
            if best is None or m['frames'] < best['frames']:
                best = dict(m, size=size, key=key)
    return best


def tissue_score(dcm_path):
    """Load one DICOM instance and report the fraction of non-white pixels."""
    from wsidicom import WsiDicom
    wsi = WsiDicom.open([dcm_path])
    try:
        lv = len(wsi.levels) - 1
        dims = (wsi.levels[lv].size.width, wsi.levels[lv].size.height)
        # cap the read so a stray high-resolution instance cannot blow up memory
        if dims[0] * dims[1] > 12_000_000:
            dims = (int(dims[0] / 2), int(dims[1] / 2))
        a = np.asarray(wsi.read_region((0, 0), lv, dims).convert('RGB'))
        grey = a.mean(axis=2)
        nonwhite = float((grey < 235).mean() * 100)
        sat = float(((a.max(axis=2).astype(int) - a.min(axis=2)) > 30).mean() * 100)
        return nonwhite, sat, dims
    finally:
        wsi.close()


def preview(args):
    df = pd.read_csv(MANIFEST)
    if args.desc:
        df = df[df['SeriesDescription'] == args.desc]
    os.makedirs(args.out, exist_ok=True)
    cache = os.path.join(args.out, 'previews')
    os.makedirs(cache, exist_ok=True)

    def work(row):
        uid = str(row['crdc_series_uuid'])
        dest = os.path.join(cache, f'{uid}.dcm')
        try:
            if not (os.path.isfile(dest) and os.path.getsize(dest) > 100_000):
                items = list_sizes(uid)
                if not items:
                    return dict(series=uid, patient=row['PatientID'], ok=False, note='no objects')
                pick = pick_volume_level(items)
                if pick is None:
                    return dict(series=uid, patient=row['PatientID'], ok=False,
                                note='no VOLUME level')
                size, key = pick['size'], pick['key']
                with _open(f'{BUCKET}/{key}', timeout=300) as r, open(dest + '.part', 'wb') as f:
                    while True:
                        c = r.read(1 << 20)
                        if not c:
                            break
                        f.write(c)
                os.replace(dest + '.part', dest)
            nw, sat, dims = tissue_score(dest)
            return dict(series=uid, patient=row['PatientID'], desc=row['SeriesDescription'],
                        size_MB=row['size_MB'], nonwhite=round(nw, 2), sat=round(sat, 2),
                        w=dims[0], h=dims[1], ok=True)
        except Exception as e:
            return dict(series=uid, patient=row['PatientID'], ok=False,
                        note=f'{type(e).__name__}: {str(e)[:80]}')

    rows, t0 = [], time.time()
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = [ex.submit(work, r) for _, r in df.iterrows()]
        for i, f in enumerate(as_completed(futs), 1):
            rows.append(f.result())
            if i % 25 == 0:
                print(f'  {i}/{len(futs)}  {(time.time()-t0)/60:.1f} min', flush=True)
    out = pd.DataFrame(rows)
    p = os.path.join(args.out, 'series_preview.csv')
    out.to_csv(p, index=False)
    ok = out[out['ok'] == True]                                  # noqa: E712
    print(f'\npreviewed {len(ok)}/{len(out)} series -> {p}')
    if len(ok):
        print(ok.sort_values('nonwhite', ascending=False).head(10)
              [['patient', 'nonwhite', 'sat', 'size_MB']].to_string(index=False))


def select(args):
    p = os.path.join(args.out, 'series_preview.csv')
    df = pd.read_csv(p)
    df = df[(df['ok'] == True)]                                  # noqa: E712
    # Two criteria, in this order: enough tissue at all (non-white fraction), then the most
    # convincing stain (saturation). Ranking on non-white alone picks large pale scans — one case
    # scored non-white 99.6% but saturation 3.9%, against a sibling slide at 23.2% / 17.5%.
    cand = df[df['nonwhite'] >= args.min_tissue]
    best = cand.sort_values('sat', ascending=False).drop_duplicates('patient')
    good = best
    print(f'patients previewed: {df["patient"].nunique()}')
    print(f'patients with >= {args.min_tissue}% non-white: {len(len(cand) and best) and len(best)}')
    print(f'patients below threshold (need another slide or exclusion): '
          f'{df["patient"].nunique() - len(best)}')
    sel = os.path.join(args.out, 'selected_series.csv')
    good.to_csv(sel, index=False)
    man = pd.read_csv(MANIFEST)
    sub = man[man['crdc_series_uuid'].isin(good['series'])]
    mp = os.path.join(args.out, 'manifest_selected.csv')
    sub.to_csv(mp, index=False)
    print(f'\nselected {len(sub)} series / {sub["size_MB"].sum()/1024:.1f} GB')
    print(f'  median nonwhite {good["nonwhite"].median():.1f}%  median sat {good["sat"].median():.1f}%')
    print(f'  list: {sel}\n  manifest subset: {mp}')
    print(f'\nnext: python cptac_idc_download.py --manifest "{mp}" --workers 128 --out <dest>')


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('stage', choices=['preview', 'select', 'fetch'])
    ap.add_argument('--out', default=r'K:\TCGA-BRCA\cptac_preview')
    ap.add_argument('--dest', default=r'K:\TCGA-BRCA\cptac_brca\dcm')
    ap.add_argument('--workers', type=int, default=24)
    ap.add_argument('--desc', default=None)
    ap.add_argument('--min-tissue', type=float, default=10.0)
    a = ap.parse_args()
    if a.stage == 'preview':
        preview(a)
    elif a.stage == 'select':
        select(a)
    else:
        print('fetch: run cptac_idc_download.py on manifest_selected.csv (see select output)')


if __name__ == '__main__':
    import urllib.parse  # noqa: F401  (used by list_sizes)
    main()
