"""L1 Stage 1 — 切块 (tile extraction)。

以子进程方式调用项目内 preprocess_wsi.py (与内部 800 例完全相同的参数),
同时:
  * 实时把输出 tee 到日志文件 + 控制台 (双击 bat 即可看到实时进度)
  * 解析 "[INFO] 处理:" / "-> 提取了 N 个瓦片" 统计进度与 ETA
  * 把结构化进度写入 l1_progress.json 供 l1_status.bat 查询

可重复运行: --skip_existing 跳过已有 >50 瓦片的患者。
"""
import os, sys, re, json, time, subprocess

PROJ   = r'E:\work\HistoPrognostics-main'
WS     = os.path.join(PROJ, 'L1_holdout')
PY     = os.path.join(PROJ, '.venv_rocm', 'Scripts', 'python.exe')
WSI    = os.path.join(PROJ, 'preprocess_wsi.py')
SRC    = r'F:\data\raw_slides_holdout_one'
OUT    = r'K:\data\extracted_tiles_holdout_20x'
LOG    = os.path.join(WS, 'logs', 'stage1_tiles.log')
PROG   = os.path.join(WS, 'l1_progress.json')

CMD = [PY, '-u', WSI,
       '--wsi_dir', SRC,
       '--output_dir', OUT,
       '--roi_strategy', 'front',
       '--magnification', '20x',
       '--tile_size', '512',
       '--file_format', 'svs',
       '--n_regions', '4',
       '--skip_existing']


def set_prog(**kw):
    p = {}
    if os.path.exists(PROG):
        try:
            p = json.load(open(PROG, encoding='utf-8'))
        except Exception:
            p = {}
    p.update(kw)
    json.dump(p, open(PROG, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def main():
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    n_expected = len([f for f in os.listdir(SRC) if f.endswith('.svs')])
    print(f'[Stage1] 切块开始: {n_expected} 张切片 -> {OUT}', flush=True)
    set_prog(stage1_running=True, stage1_done=False,
             tiles_total_expected=n_expected, tiles_started=0,
             tiles_done=0, tiles_total=0)

    log_f = open(LOG, 'a', encoding='utf-8')
    log_f.write(f'\n===== Stage1 run @ {time.strftime("%Y-%m-%d %H:%M:%S")} =====\n')
    log_f.flush()

    proc = subprocess.Popen(CMD, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True,
                            encoding='utf-8', errors='replace', bufsize=1)
    n_done = 0
    n_tiles = 0
    t0 = time.time()
    last_upd = 0
    cur_pid = ''

    re_start = re.compile(r'\[INFO\] 处理: (TCGA-\S+)')
    re_tiles = re.compile(r'提取了 (\d+) 个瓦片')
    re_skip  = re.compile(r'\[SKIP\] (TCGA-\S+)')

    for line in proc.stdout:
        sys.stdout.write(line)
        sys.stdout.flush()
        log_f.write(line)

        m = re_start.search(line)
        if m:
            cur_pid = m.group(1)
        ms = re_skip.search(line)
        if ms:
            n_done += 1
        mt = re_tiles.search(line)
        if mt:
            n_tiles += int(mt.group(1))
            n_done += 1

        if n_done != last_upd:
            last_upd = n_done
            el = time.time() - t0
            rate = n_done / el if el > 0 else 0
            eta_min = (n_expected - n_done) / rate / 60 if rate > 0 else -1
            set_prog(tiles_done=n_done, tiles_total=n_tiles,
                     tiles_current=cur_pid, tiles_eta_min=round(eta_min, 1))
            log_f.flush()

    proc.wait()
    log_f.close()
    # 汇总磁盘上的实际瓦片/患者数
    n_pat = 0
    n_tile = 0
    if os.path.isdir(OUT):
        for d in os.listdir(OUT):
            dp = os.path.join(OUT, d)
            if os.path.isdir(dp) and d.startswith('TCGA'):
                n_pat += 1
                n_tile += len([f for f in os.listdir(dp)
                               if f.lower().endswith(('.jpg', '.jpeg', '.png'))])
    ok = proc.returncode == 0
    set_prog(stage1_running=False, stage1_done=ok,
             tiles_patients_on_disk=n_pat, tiles_on_disk=n_tile,
             tiles_returncode=proc.returncode)
    print(f'\n[Stage1] 结束 returncode={proc.returncode} | '
          f'磁盘患者 {n_pat}, 瓦片 {n_tile}', flush=True)


if __name__ == '__main__':
    main()
