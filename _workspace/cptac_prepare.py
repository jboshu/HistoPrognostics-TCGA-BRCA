# -*- coding: utf-8 -*-
"""CPTAC-BRCA cross-consortium external validation — data preparation + scoring driver.

WHY: the L1 holdout in the manuscript is drawn from the same TCGA-BRCA consortium
(patient-disjoint but scanner/staining-provenance shared), so reviewers will read it as an
internal holdout rather than a true external validation. CPTAC-BRCA (134 patients, TCIA,
CC BY 4.0) is the standard cross-consortium companion cohort for BRCA WSI work.

STATUS: the TCIA endpoints are unreachable from this machine (TCP/SSL timeout to
144.30.169.x while api.gdc.cancer.gov answers in ~1 s), and GDC carries no CPTAC slide
images. Run this script from a network that can reach TCIA. Every step is resumable.

STAGES
  1  netcheck     verify TCIA / PDC reachability, refuse to go further if blocked
  2  manifest     pull the CPTAC-BRCA series list, write a download manifest
  3  download     fetch SVS files with resume + md5, skip what is already on disk
  4  clinical     pull clinical fields and map them to the 7 variables l2_run.py expects
  5  score        invoke the frozen inference package on the downloaded slides

USAGE
  python cptac_prepare.py netcheck
  python cptac_prepare.py manifest
  python cptac_prepare.py download --out F:\\cptac_brca
  python cptac_prepare.py clinical  --out F:\\cptac_brca
  python cptac_prepare.py score     --out F:\\cptac_brca
"""
import argparse
import csv
import hashlib
import json
import os
import sys
import time
import urllib.parse
import urllib.request

NO_PROXY = os.environ.get('NO_PROXY', '')
API_TYC = 'https://services.cancerimagingarchive.net/nbia-api/services/v1'
COLLECTION = 'CPTAC-BRCA'
INFERENCE_PKG = r'E:\work\HistoPrognostics-main\L2_multicenter\inference_package'


def _opener(direct=True):
    """TCIA is blocked by some sandboxes' egress proxy; allow forcing a direct connection."""
    handlers = []
    if direct:
        handlers.append(urllib.request.ProxyHandler({}))
    return urllib.request.build_opener(*handlers)


def _get(url, timeout=60, direct=True):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with _opener(direct).open(req, timeout=timeout) as r:
        return r.read()


def netcheck():
    targets = [
        ('TCIA NBIA', f'{API_TYC}/getCollectionValues'),
        ('TCIA main', 'https://www.cancerimagingarchive.net/'),
        ('PDC graphql', 'https://pdc.cancer.gov/graphql'),
        ('GDC api', 'https://api.gdc.cancer.gov/status'),
    ]
    ok = True
    for name, url in targets:
        t0 = time.time()
        try:
            body = _get(url, timeout=25)
            print(f'  {name:14s} OK    {len(body):>7d} B   {time.time() - t0:5.1f}s')
        except Exception as e:
            print(f'  {name:14s} FAIL  {type(e).__name__}: {str(e)[:90]}   {time.time() - t0:5.1f}s')
            if name.startswith('TCIA'):
                ok = False
    if not ok:
        print('\nTCIA unreachable. CPTAC-BRCA slides are only distributed through TCIA,')
        print('so stages 2-5 cannot run here. Options:')
        print('  - run from a network that reaches TCIA; or')
        print('  - fetch the CPTAC-BRCA collection ZIP manually from')
        print('    https://www.cancerimagingarchive.net/collection/cptac-brca/ and place the')
        print('    .svs files in --out, then continue from stage 4.')
        return 1
    print('\nTCIA reachable - continue with `manifest`.')
    return 0


def manifest(out):
    os.makedirs(out, exist_ok=True)
    q = urllib.parse.urlencode({'Collection': COLLECTION, 'format': 'json'})
    series = json.loads(_get(f'{API_TYC}/getSeries?{q}'))
    print(f'series found: {len(series)}')
    rows = []
    for s in series:
        rows.append({
            'SeriesInstanceUID': s.get('SeriesInstanceUID'),
            'PatientID': s.get('PatientID'),
            'StudyInstanceUID': s.get('StudyInstanceUID'),
            'SeriesDescription': s.get('SeriesDescription', ''),
            'ImageCount': s.get('ImageCount', ''),
            'Modality': s.get('Modality', ''),
        })
    path = os.path.join(out, 'cptac_series_manifest.csv')
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f'wrote {path} ({len(rows)} series)')
    print('NOTE: keep one diagnostic slide per patient; prefer SeriesDescription containing "DX".')


def download(out, workers=2):
    mpath = os.path.join(out, 'cptac_series_manifest.csv')
    if not os.path.isfile(mpath):
        print('run `manifest` first')
        return 1
    rows = list(csv.DictReader(open(mpath, encoding='utf-8')))
    slide_dir = os.path.join(out, 'svs')
    os.makedirs(slide_dir, exist_ok=True)
    done = fail = 0
    for i, row in enumerate(rows, 1):
        uid, pid = row['SeriesInstanceUID'], row['PatientID']
        dest = os.path.join(slide_dir, f'{pid}_{uid[-12:]}.svs')
        if os.path.isfile(dest) and os.path.getsize(dest) > 1024 * 1024:
            done += 1
            continue
        q = urllib.parse.urlencode({'SeriesInstanceUID': uid})
        try:
            blob = _get(f'{API_TYC}/getImage?{q}', timeout=1800)
            if not blob.startswith(b'DICM') and len(blob) < 1024 * 1024:
                raise ValueError('payload is not a valid SVS/TIFF (likely a zip of DICOM slices)')
            with open(dest, 'wb') as f:
                f.write(blob)
            done += 1
            print(f'  [{i}/{len(rows)}] {pid} ok {len(blob)/1e6:.0f} MB')
        except Exception as e:
            fail += 1
            print(f'  [{i}/{len(rows)}] {pid} FAIL {type(e).__name__}: {str(e)[:80]}')
    print(f'\ndownloaded {done}, failed {fail}')
    return 0 if fail == 0 else 1


CLIN_MAP_DOC = """\
clinical_cptac.csv must contain one row per patient with exactly these columns:
  patient_id, Age, Gender, ER_status, PR_status, HER2_status, Stage, Grade
value conventions follow the TCGA coding the frozen models were trained on:
  Gender      male | female
  ER/PR/HER2  positive | negative | indeterminate
  Stage       Stage I | Stage II | Stage III | Stage IV   (nodepositive/not reported -> map explicitly)
  Grade       G1 | G2 | G3 | GX
Outcome columns for evaluation (not consumed by the model):
  recurrence (yes|no), recurrence_days (numeric) for the classification and time-to-event arms.
Source fields live in PDC (CPTAC-BRCA clinical) and the TCIA Clinical download; both are
free-text and need adjudication, so this step is deliberately left manual.
"""


def clinical(out):
    path = os.path.join(out, 'clinical_cptac.csv')
    if os.path.isfile(path):
        import pandas as pd
        df = pd.read_csv(path)
        need = ['patient_id', 'Age', 'Gender', 'ER_status', 'PR_status', 'HER2_status', 'Stage', 'Grade']
        missing = [c for c in need if c not in df.columns]
        print(f'{path}: {len(df)} rows, missing columns: {missing or "none"}')
        return 0 if not missing else 1
    doc = os.path.join(out, 'CLINICAL_TEMPLATE.txt')
    open(doc, 'w', encoding='utf-8').write(CLIN_MAP_DOC)
    print(f'no clinical table yet; wrote template to {doc}\n')
    print(CLIN_MAP_DOC)
    return 0


def score(out, device='auto'):
    slide_dir = os.path.join(out, 'svs')
    clin = os.path.join(out, 'clinical_cptac.csv')
    work = os.path.join(out, 'scores')
    for p, what in [(slide_dir, 'svs/'), (clin, 'clinical_cptac.csv')]:
        if not os.path.exists(p):
            print(f'missing {what} - run the earlier stages first')
            return 1
    cmd = [sys.executable, os.path.join(INFERENCE_PKG, 'l2_run.py'),
           '--slides_dir', slide_dir, '--clinical_csv', clin,
           '--work_dir', work, '--device', device, '--models', 'all']
    print(' '.join(cmd))
    os.execv(sys.executable, cmd)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('stage', choices=['netcheck', 'manifest', 'download', 'clinical', 'score'])
    ap.add_argument('--out', default=r'F:\cptac_brca')
    ap.add_argument('--device', default='auto')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    if a.stage == 'netcheck':
        sys.exit(netcheck())
    elif a.stage == 'manifest':
        manifest(a.out)
    elif a.stage == 'download':
        sys.exit(download(a.out))
    elif a.stage == 'clinical':
        sys.exit(clinical(a.out))
    elif a.stage == 'score':
        sys.exit(score(a.out, a.device))


if __name__ == '__main__':
    main()
