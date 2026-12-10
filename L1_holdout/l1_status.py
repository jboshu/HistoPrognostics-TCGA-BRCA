"""L1 监控仪表盘 — 双击 l1_status.bat 即可查看。

显示:
  * 当前哪些 Stage 正在运行 (检测 python 进程命令行)
  * 各阶段磁盘产物进度 (选片/切块/区域/嵌入)
  * l1_progress.json 里的实时计数与 ETA
  * 下一步建议
"""
import os, json, glob, subprocess, datetime

WS   = r'E:\work\HistoPrognostics-main\L1_holdout'
PROG = os.path.join(WS, 'l1_progress.json')
SEL  = r'F:\data\raw_slides_holdout_one'
TILES= r'K:\data\extracted_tiles_holdout_20x'
REG  = TILES + '_regions'
EMB  = r'E:\work\HistoPrognostics-main\contrastive\data\embeddings_holdout_20x_phikon-v2'


def load_prog():
    if os.path.exists(PROG):
        try:
            return json.load(open(PROG, encoding='utf-8'))
        except Exception:
            return {}
    return {}


def count_patients(d):
    if not os.path.isdir(d):
        return 0
    return len([x for x in os.listdir(d)
                if os.path.isdir(os.path.join(d, x)) and x.startswith('TCGA')])


def count_tiles(d):
    n = 0
    if not os.path.isdir(d):
        return 0
    for p in os.listdir(d):
        dp = os.path.join(d, p)
        if os.path.isdir(dp) and p.startswith('TCGA'):
            n += len([f for f in os.listdir(dp)
                      if f.lower().endswith(('.jpg', '.jpeg', '.png'))])
    return n


def count_npy(d):
    if not os.path.isdir(d):
        return 0
    return len([f for f in os.listdir(d) if f.endswith('.npy')])


def running_stages():
    """检测正在运行的 l1_stage* python 进程。"""
    found = set()
    try:
        out = subprocess.run(
            ['powershell', '-NoProfile', '-Command',
             "Get-CimInstance Win32_Process | Where-Object {$_.Name -like 'python*'} "
             "| Select-Object -ExpandProperty CommandLine"],
            capture_output=True, text=True, timeout=30).stdout
        for tag in ['l1_stage0', 'l1_stage1', 'l1_stage2', 'l1_stage3']:
            if tag in out:
                found.add(tag)
    except Exception:
        pass
    return found


def fmt_eta(min_):
    if min_ is None or min_ < 0:
        return '?'
    if min_ < 60:
        return f'{min_:.0f} 分钟'
    return f'{min_/60:.1f} 小时'


def main():
    p = load_prog()
    run = running_stages()
    N = p.get('n_holdout_patients', 262)

    print('=' * 66)
    print(f'  L1 外部验证监控   {datetime.datetime.now():%Y-%m-%d %H:%M:%S}')
    print('=' * 66)

    # ---- 运行状态 ----
    if run:
        print(f'  ▶ 正在运行: {", ".join(sorted(run))}')
    else:
        print('  ● 当前无 L1 进程在运行')
    print('-' * 66)

    # ---- Stage0 ----
    s0 = '完成' if p.get('stage0_done') else ('运行中' if 'l1_stage0' in run else '未开始')
    print(f'  [Stage0] 临床数据准备 ......... {s0}')
    if p.get('stage0_done'):
        print(f'           患者 {p.get("n_holdout_patients")} 例 | 选片 {p.get("n_selected_slides")} 张 | '
              f'可用DFI {p.get("usable_dfi")}(事件{p.get("dfi_events")}) '
              f'PFI {p.get("usable_pfi")}(事件{p.get("pfi_events")})')
    print()

    # ---- Stage1 切块 ----
    n_slides = len([f for f in os.listdir(SEL) if f.endswith('.svs')]) if os.path.isdir(SEL) else 0
    n_tile_pat = count_patients(TILES)
    n_tiles = count_tiles(TILES)
    n_reg = count_patients(REG)
    s1 = '完成' if p.get('stage1_done') else ('运行中' if 'l1_stage1' in run else '未开始')
    print(f'  [Stage1] 切块 (tiles) ......... {s1}')
    print(f'           患者目录 {n_tile_pat}/{n_slides} | 瓦片 {n_tiles:,} | 区域文件 {n_reg}/{n_slides}')
    if 'l1_stage1' in run:
        print(f'           当前: {p.get("tiles_current","")} | ETA {fmt_eta(p.get("tiles_eta_min"))}')
    print()

    # ---- Stage2 嵌入 ----
    n_npy = count_npy(EMB)
    s2 = '完成' if p.get('stage2_done') else ('运行中' if 'l1_stage2' in run else '未开始')
    print(f'  [Stage2] Phikon-v2 嵌入 ........ {s2}')
    print(f'           .npy {n_npy}/{p.get("emb_total", n_slides)}')
    if 'l1_stage2' in run:
        print(f'           ETA {fmt_eta(p.get("emb_eta_min"))}')
    print()

    # ---- Stage3 评估 ----
    s3 = '完成' if p.get('stage3_done') else ('运行中' if 'l1_stage3' in run else '未开始')
    print(f'  [Stage3] 推理+评估 ............ {s3}')
    if p.get('stage3_done'):
        rj = os.path.join(WS, 'l1_eval_results.json')
        if os.path.exists(rj):
            r = json.load(open(rj, encoding='utf-8'))
            for m in r.get('models', []):
                line = f'           {m["model"]:<9} AUC={m.get("AUC","-")}'
                if 'Cindex_DFI' in m:
                    line += f'  C-index(DFI)={m["Cindex_DFI"]}'
                if 'KM_logrank_p_DFI' in m:
                    line += f'  KM-p={m["KM_logrank_p_DFI"]}'
                print(line)
    print('-' * 66)

    # ---- 下一步建议 ----
    if not p.get('stage0_done'):
        print('  建议: 先运行 l1_stage0.bat')
    elif n_tile_pat < n_slides:
        print('  建议: 运行 l1_stage1.bat 切块 (可随时中断, 会自动续跑)')
    elif n_npy < n_slides:
        print('  建议: 运行 l1_stage2.bat 提取嵌入 (需 Stage1 完成)')
    elif not p.get('stage3_done'):
        print('  建议: 运行 l1_stage3.bat 做推理与评估')
    else:
        print('  ✓ 全流程已完成, 查看 l1_eval_results.json / holdout_predictions.csv')
    print('=' * 66)


if __name__ == '__main__':
    main()
