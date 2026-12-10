# -*- coding: utf-8 -*-
"""L3 reader study: download the 44 missing Test-set diagnostic SVS (original 200-patient
slides no longer present locally). GDC open-access, md5-verified, resume-friendly.
Destination: F:\\data\\raw_slides_200test\\{file_id}\\{file_name}
After completion, re-run l3_prepare_reader_study.py to refresh the case list (expect 157/157).
"""
import os, json, time, hashlib, subprocess, urllib.request, urllib.parse
import pandas as pd
from concurrent.futures import ThreadPoolExecutor, as_completed

OUT = r'E:\work\HistoPrognostics-main\L3_reader_study'
DEST = r'F:\data\raw_slides_200test'
LOG = os.path.join(OUT, 'l3_missing_download_log.txt')
API = 'https://api.gdc.cancer.gov'
N_WORKERS = 8
CURL = r'C:\Windows\System32\curl.exe'
if not os.path.exists(CURL):
    CURL = r'C:\Program Files\Git\mingw64\bin\curl.exe'

missing = [m[0] for m in json.load(open(os.path.join(OUT, 'l3_prep_summary.json'), encoding='utf-8'))['missing']]

def log(msg):
    line = time.strftime('%H:%M:%S ') + msg
    print(line, flush=True)
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(line + '\n')

def gdc(endpoint, params, retries=5):
    url = f'{API}/{endpoint}?{urllib.parse.urlencode(params)}'
    for i in range(retries):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                return json.loads(r.read().decode())
        except Exception as e:
            log(f'  query attempt {i+1} failed: {e}'); time.sleep(4)
    raise RuntimeError('GDC query failed: ' + endpoint)

def find_slide(pid):
    filt = {
        'op': 'and', 'content': [
            {'op': 'in', 'content': {'field': 'cases.submitter_id', 'value': [pid]}},
            {'op': 'in', 'content': {'field': 'experimental_strategy', 'value': ['Diagnostic Slide']}},
            {'op': 'in', 'content': {'field': 'data_format', 'value': ['SVS']}},
            {'op': 'in', 'content': {'field': 'access', 'value': ['open']}},
        ]}
    d = gdc('files', {'filters': json.dumps(filt),
                      'fields': 'file_id,file_name,file_size,md5sum',
                      'format': 'json', 'size': '20'})
    hits = d['data']['hits']
    if not hits:
        return None
    # prefer 01Z DX1, then any 01Z, then largest
    def key(h):
        n = h['file_name']
        return (0 if ('-01Z-' in n and 'DX1' in n) else (1 if '-01Z-' in n else 2), -int(h['file_size']))
    return sorted(hits, key=key)[0]

def md5_of(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 22), b''):
            h.update(chunk)
    return h.hexdigest()

def download_one(row):
    fid, name, size, md5 = row['file_id'], row['file_name'], int(row['file_size']), row['md5sum']
    d = os.path.join(DEST, fid); os.makedirs(d, exist_ok=True)
    tgt = os.path.join(d, name)
    if os.path.exists(tgt) and os.path.getsize(tgt) == size and md5_of(tgt) == md5:
        return fid, 'present-ok'
    url = f'{API}/data/{fid}'
    for attempt in range(1, 8):
        cmd = [CURL, '-sS', '-f', '-L', '-C', '-', '--max-time', '7200',
               '--retry', '3', '--retry-delay', '5', '-o', tgt, url]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode in (0, 33) and os.path.exists(tgt) and os.path.getsize(tgt) == size:
            if md5_of(tgt) == md5:
                return fid, 'ok'
            log(f'{name}: md5 mismatch, redownloading from scratch')
            os.remove(tgt)
        else:
            log(f'{name}: rc={r.returncode} {r.stderr.strip()[:140]}')
        time.sleep(8 * attempt)
    return fid, 'FAILED'

# ---------------- build manifest ----------------
log(f'== resolving {len(missing)} missing test slides on GDC ==')
rows, nofile = [], []
for pid in missing:
    h = find_slide(pid)
    if h is None:
        nofile.append(pid); log(f'{pid}: NO diagnostic SVS on GDC')
    else:
        rows.append(dict(pid=pid, **h))
        log(f'{pid}: {h["file_name"]} ({int(h["file_size"])/1e9:.2f} GB)')
man = pd.DataFrame(rows)
man.to_csv(os.path.join(OUT, 'l3_missing_slides_manifest.csv'), index=False)
if nofile:
    log('WARNING no GDC slide for: ' + ', '.join(nofile))
if len(man) == 0:
    raise SystemExit('nothing to download')

os.makedirs(DEST, exist_ok=True)
log(f'== downloading {len(man)} files, {man["file_size"].astype(int).sum()/1e9:.1f} GB, workers={N_WORKERS} ==')
done, failed = 0, []
with ThreadPoolExecutor(max_workers=N_WORKERS) as ex:
    futs = {ex.submit(download_one, row): row for _, row in man.iterrows()}
    for fut in as_completed(futs):
        fid, status = fut.result(); done += 1
        if status == 'FAILED':
            failed.append(fid)
        log(f'progress {done}/{len(man)} | {futs[fut]["file_name"]} -> {status}')
log(f'== finished: {done - len(failed)}/{len(man)} ok, {len(failed)} failed ==')
json.dump({'failed': failed, 'no_gdc_slide': nofile},
          open(os.path.join(OUT, 'l3_missing_download_result.json'), 'w'), indent=1)
print('DONE. Now re-run l3_prepare_reader_study.py to rebuild the case list.')
