# -*- coding: utf-8 -*-
"""CPTAC-BRCA download from IDC's public S3 bucket, with tunable concurrency.

Why this exists: TCIA's NBIA API does not index CPTAC-BRCA (only CMB-BRCA and TCGA-BRCA appear
among its 157 collections), and the Aspera Faspex package endpoint is unreachable from here.
IDC mirrors the same collection as DICOM in the public, anonymous-readable bucket
`s3://idc-open-data/`, which lists and downloads fine — but a single connection measured
~16 KB/s, which would take ~98 days for the full 120 GB. This tool exists so the transfer can be
parallelised: the bottleneck looks like per-connection shaping rather than total bandwidth, so
N concurrent streams may scale close to linearly. Test with a small subset first.

Layout on S3:  s3://idc-open-data/<crdc_series_uuid>/<instance_uuid>.dcm
HTTPS form:    https://idc-open-data.s3.amazonaws.com/<crdc_series_uuid>/<instance_uuid>.dcm
Region:        us-east-1 (needed if you use the AWS CLI instead of raw HTTPS)

USAGE
  # one series, as a speed probe
  python cptac_idc_download.py --manifest cptac_idc_manifest.csv --limit-series 1 --workers 8

  # only the diagnostic tumour slides, 8 parallel streams
  python cptac_idc_download.py --manifest cptac_idc_manifest.csv \
      --desc "HE tumor_tissue" --workers 8 --out F:\\cptac_brca\\dcm

  # everything
  python cptac_idc_download.py --manifest cptac_idc_manifest.csv --workers 16 --out F:\\cptac_brca\\dcm
"""
import argparse
import os
import re
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

import pandas as pd

BUCKET = 'https://idc-open-data.s3.amazonaws.com'
LOCK = threading.Lock()
DONE = {'bytes': 0, 'files': 0, 'failed': 0}
T0 = time.time()


def _open(url, timeout=120):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    return urllib.request.urlopen(req, timeout=timeout)


def list_objects(prefix, timeout=120):
    """List every object key under a series prefix (public bucket, anonymous)."""
    keys, token = [], None
    while True:
        url = f'{BUCKET}/?list-type=2&prefix={prefix}/&max-keys=1000'
        if token:
            url += f'&continuation-token={urllib.parse.quote(token)}'
        xml = _open(url, timeout).read().decode('utf-8', 'ignore')
        keys += re.findall(r'<Key>(.*?)</Key>', xml)
        m = re.search(r'<NextContinuationToken>(.*?)</NextContinuationToken>', xml)
        if not m:
            break
        token = m.group(1)
    return keys


def fetch(key, dest_dir, retries=3):
    name = key.rsplit('/', 1)[-1]
    dest = os.path.join(dest_dir, name)
    if os.path.isfile(dest) and os.path.getsize(dest) > 1024:
        with LOCK:
            DONE['bytes'] += os.path.getsize(dest)
            DONE['files'] += 1
        return True
    for attempt in range(retries):
        try:
            with _open(f'{BUCKET}/{key}') as r, open(dest + '.part', 'wb') as f:
                while True:
                    chunk = r.read(1 << 20)
                    if not chunk:
                        break
                    f.write(chunk)
                    with LOCK:
                        DONE['bytes'] += len(chunk)
            os.replace(dest + '.part', dest)
            with LOCK:
                DONE['files'] += 1
            return True
        except Exception as e:
            if attempt == retries - 1:
                with LOCK:
                    DONE['failed'] += 1
                print(f'  FAIL {name}: {type(e).__name__} {str(e)[:70]}')
                return False
            time.sleep(2 * (attempt + 1))


def progress(total_expected):
    while DONE['files'] + DONE['failed'] < total_expected:
        time.sleep(5)
        el = time.time() - T0
        mb = DONE['bytes'] / 1e6
        rate = mb / el if el else 0
        print(f'  {mb:8.1f} MB  {DONE["files"]:4d} files  {rate:6.2f} MB/s  '
              f'elapsed {el/60:.1f} min', flush=True)
        if rate > 0.01:
            remain = (total_expected - DONE['files'])
            if remain > 0:
                pass
    el = time.time() - T0
    print(f'\ndone: {DONE["bytes"]/1e6:.1f} MB, {DONE["files"]} files, {DONE["failed"]} failed, '
          f'{el/60:.1f} min, average {DONE["bytes"]/1e6/el:.2f} MB/s')


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--manifest', required=True)
    ap.add_argument('--out', default=r'F:\cptac_brca\dcm')
    ap.add_argument('--workers', type=int, default=8)
    ap.add_argument('--desc', default=None, help='filter on SeriesDescription, e.g. "HE tumor_tissue"')
    ap.add_argument('--limit-series', type=int, default=None, help='download only the first N series')
    ap.add_argument('--patient', default=None, help='single PatientID')
    ap.add_argument('--one-slide-per-patient', action='store_true',
                    help='keep only the largest series per patient (diagnostic proxy)')
    ap.add_argument('--sample-patients', type=int, default=None,
                    help='randomly sample N patients (fixed seed, reproducible)')
    ap.add_argument('--seed', type=int, default=42)
    a = ap.parse_args()

    df = pd.read_csv(a.manifest)
    if a.desc:
        df = df[df['SeriesDescription'] == a.desc]
    if a.patient:
        df = df[df['PatientID'].astype(str) == a.patient]
    if a.one_slide_per_patient or a.sample_patients:
        # keep one slide per patient, preferring the largest series (best tissue coverage)
        df = df.sort_values('size_MB', ascending=False).drop_duplicates('PatientID')
    if a.sample_patients:
        df = df.sample(min(a.sample_patients, len(df)), random_state=a.seed)
    if a.limit_series:
        df = df.head(a.limit_series)
    print(f'selected {len(df)} series / {df["PatientID"].nunique()} patients / '
          f'{df["size_MB"].sum()/1024:.1f} GB')

    os.makedirs(a.out, exist_ok=True)
    print('listing objects ...', flush=True)
    tasks = []
    for _, r in df.iterrows():
        prefix = str(r['crdc_series_uuid'])
        sub = os.path.join(a.out, f"{r['PatientID']}_{prefix[:8]}")
        os.makedirs(sub, exist_ok=True)
        try:
            for k in list_objects(prefix):
                tasks.append((k, sub))
        except Exception as e:
            print(f'  list FAIL {prefix}: {type(e).__name__} {str(e)[:70]}')
    print(f'objects to fetch: {len(tasks)}  (concurrency {a.workers})', flush=True)

    th = threading.Thread(target=progress, args=(len(tasks),), daemon=True)
    th.start()
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(fetch, k, d) for k, d in tasks]
        for _ in as_completed(futs):
            pass
    time.sleep(6)
    print(f'\nsaved to {a.out}')


if __name__ == '__main__':
    import urllib.parse  # used in list_objects
    main()
