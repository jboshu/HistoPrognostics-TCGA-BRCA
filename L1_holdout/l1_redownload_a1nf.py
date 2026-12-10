# -*- coding: utf-8 -*-
"""重下载损坏切片 TCGA-E9-A1NF (file_id d0057c5b-...).
流程: GDC 取 md5 -> curl 下载到 .new -> md5 验证 -> 原子替换(旧文件进回收站)
      -> 更新 raw_slides_holdout_one 硬链接 -> openslide 验证
"""
import os, sys, time, hashlib, subprocess, urllib.request, urllib.parse

FID = 'd0057c5b-a658-4259-9f05-aa310a8d1e74'
NAME = 'TCGA-E9-A1NF-01Z-00-DX1.08779060-F710-45CB-A016-56D3C5B745E0.svs'
API = 'https://api.gdc.cancer.gov'
RAW = r'F:\data\raw_slides_holdout'
ONE = r'F:\data\raw_slides_holdout_one'
CURL = r'C:\Windows\System32\curl.exe'


def log(m):
    print(time.strftime('%H:%M:%S ') + m, flush=True)


def gdc(endpoint, params, retries=5):
    url = f'{API}/{endpoint}?{urllib.parse.urlencode(params)}'
    for i in range(retries):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                import json
                return json.loads(r.read().decode())
        except Exception as e:
            log(f'gdc api retry {i+1}: {e}')
            time.sleep(5 * (i + 1))
    raise RuntimeError('gdc api failed')


def md5_of(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 22), b''):
            h.update(chunk)
    return h.hexdigest()


def trash(path):
    """移入回收站 (PowerShell SendToRecycleBin)"""
    cmd = ('Add-Type -AssemblyName Microsoft.VisualBasic; '
           '[Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile('
           f"'{path}', 'OnlyErrorDialogs', 'SendToRecycleBin')")
    r = subprocess.run(['powershell.exe', '-NoProfile', '-Command', cmd],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f'recycle failed: {r.stderr[:200]}')


def main():
    d = os.path.join(RAW, FID)
    os.makedirs(d, exist_ok=True)
    tgt = os.path.join(d, NAME)
    new = tgt + '.new'

    log('1/5 从 GDC 获取 md5sum ...')
    meta = gdc(f'files/{FID}', {'fields': 'md5sum,file_size', 'format': 'json'})['data']
    md5, size = meta['md5sum'], int(meta['file_size'])
    log(f'    md5={md5}  size={size:,}')

    log('2/5 curl 下载 (断点续传, 最多6次尝试) ...')
    ok = False
    for attempt in range(1, 7):
        if os.path.exists(new) and os.path.getsize(new) == size:
            pass
        else:
            cmd = [CURL, '-sS', '-f', '-L', '-C', '-', '--max-time', '3600',
                   '--retry', '3', '--retry-delay', '5',
                   '-o', new, f'{API}/data/{FID}']
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode not in (0, 33):
                log(f'    curl rc={r.returncode}: {r.stderr.strip()[:200]}')
                time.sleep(10 * attempt)
                continue
        if not os.path.exists(new) or os.path.getsize(new) != size:
            got = os.path.getsize(new) if os.path.exists(new) else 0
            log(f'    size mismatch: got {got:,} want {size:,}, retry')
            time.sleep(10 * attempt)
            continue
        log('    计算 md5 ...')
        if md5_of(new) == md5:
            ok = True
            break
        log(f'    md5 mismatch, 删除重下')
        os.remove(new)
    if not ok:
        log('[FAILED] 6 次尝试后仍无法获得完整文件')
        sys.exit(1)
    log('    md5 验证通过')

    log('3/5 原子替换 (旧损坏文件移入回收站) ...')
    if os.path.exists(tgt):
        trash(tgt)
        log(f'    旧文件已入回收站: {tgt}')
    os.rename(new, tgt)

    log('4/5 更新硬链接 ...')
    link = os.path.join(ONE, NAME)
    if os.path.exists(link):
        os.remove(link)  # 只删链接, 数据在 RAW
    os.link(tgt, link)
    log(f'    hardlink ok: {link}')

    log('5/5 openslide 验证 ...')
    import openslide
    s = openslide.OpenSlide(tgt)
    log(f'    OK dims={s.dimensions} levels={s.level_count} '
        f'mpp={s.properties.get("openslide.mpp-x")}')
    s.close()
    log('==== 完成! 接下来双击 l1_run_all.bat 即可补齐该例 (各阶段自动跳过已完成) ====')


if __name__ == '__main__':
    main()
