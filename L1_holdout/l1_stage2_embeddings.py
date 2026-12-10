"""L1 Stage 2 — Phikon-v2 嵌入提取 (GPU)。

以子进程调用 contrastive/extract_foundation_embeddings.py (与内部 800 例完全相同),
进度监控不依赖其 \\r 进度条, 而是直接轮询输出目录的 .npy 数量 (最稳健)。

* 实时进度写入 l1_progress.json 供 l1_status.bat 查询
* 原始输出 tee 到 logs/stage2_embeddings.log
* 支持断点续跑 (脚本自带跳过已有 .npy)

前置: Stage1 必须已完成 (tiles 目录存在)。
"""
import os, sys, json, time, subprocess

PROJ   = r'E:\work\HistoPrognostics-main'
WS     = os.path.join(PROJ, 'L1_holdout')
PY     = os.path.join(PROJ, '.venv_rocm', 'Scripts', 'python.exe')
SCRIPT = os.path.join(PROJ, 'contrastive', 'extract_foundation_embeddings.py')
WEIGHTS= os.path.join(PROJ, 'contrastive', 'models', 'phikon-v2_model.safetensors')
TILES  = r'K:\data\extracted_tiles_holdout_20x'
OUTDIR = os.path.join(PROJ, 'contrastive', 'data', 'embeddings_holdout_20x_phikon-v2')
LOG    = os.path.join(WS, 'logs', 'stage2_embeddings.log')
PROG   = os.path.join(WS, 'l1_progress.json')

CMD = [PY, '-u', SCRIPT,
       '--model', 'phikon-v2',
       '--local_weights', WEIGHTS,
       '--dir_tiles', TILES,
       '--output_dir', OUTDIR,
       '--batch_size', '8']

ENV = dict(os.environ,
           HF_ENDPOINT='https://hf-mirror.com',
           HIP_VISIBLE_DEVICES='0')


def set_prog(**kw):
    p = {}
    if os.path.exists(PROG):
        try:
            p = json.load(open(PROG, encoding='utf-8'))
        except Exception:
            p = {}
    p.update(kw)
    json.dump(p, open(PROG, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def count_npy():
    if not os.path.isdir(OUTDIR):
        return 0
    return len([f for f in os.listdir(OUTDIR) if f.endswith('.npy')])


def main():
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    os.makedirs(OUTDIR, exist_ok=True)

    if not os.path.isdir(TILES) or not os.listdir(TILES):
        print('[Stage2][ERROR] tiles 目录为空, 请先运行 Stage1 切块。', flush=True)
        set_prog(stage2_running=False, stage2_done=False,
                 stage2_error='tiles dir empty - run Stage1 first')
        sys.exit(1)

    n_pat = len([d for d in os.listdir(TILES)
                 if os.path.isdir(os.path.join(TILES, d)) and d.startswith('TCGA')])
    n_start = count_npy()
    print(f'[Stage2] Phikon-v2 嵌入: {n_pat} 患者, 已有 {n_start} 个 .npy', flush=True)
    set_prog(stage2_running=True, stage2_done=False,
             emb_total=n_pat, emb_done=n_start)

    log_f = open(LOG, 'a', encoding='utf-8')
    log_f.write(f'\n===== Stage2 run @ {time.strftime("%Y-%m-%d %H:%M:%S")} =====\n')
    log_f.flush()

    proc = subprocess.Popen(CMD, stdout=log_f, stderr=subprocess.STDOUT,
                            env=ENV, cwd=os.path.join(PROJ, 'contrastive'))
    t0 = time.time()
    try:
        while proc.poll() is None:
            n = count_npy()
            el = time.time() - t0
            done = max(n - n_start, 0)
            rate = done / el if el > 0 else 0
            rem = n_pat - n
            eta = rem / rate / 60 if rate > 0 else -1
            set_prog(emb_done=n, emb_eta_min=round(eta, 1))
            print(f'  [Stage2] {n}/{n_pat} .npy | 本轮新增 {done} | '
                  f'ETA≈{eta:.0f} min', flush=True)
            time.sleep(30)
    finally:
        proc.wait()
        log_f.close()

    n_final = count_npy()
    ok = proc.returncode == 0 and n_final >= n_pat * 0.95
    set_prog(stage2_running=False, stage2_done=bool(proc.returncode == 0),
             emb_done=n_final, emb_returncode=proc.returncode)
    print(f'\n[Stage2] 结束 returncode={proc.returncode} | .npy {n_final}/{n_pat}',
          flush=True)


if __name__ == '__main__':
    main()
