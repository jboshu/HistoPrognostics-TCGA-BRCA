"""L2 离线推理包 — 主入口 (双击 run_inference.bat 调用)。

用法:
    python l2_run.py --slides_dir <WSI目录> \
                     --clinical_csv <临床表.csv> \
                     --work_dir <输出目录> \
                     [--models all|image,fusion,clinical] \
                     [--device auto|cpu|cuda] [--batch_size 8]

输入:
    slides_dir   每例一个 .svs (可含 UUID 子目录), 递归查找
    clinical_csv 至少含 patient_id + Age/Gender/ER_status/PR_status/
                 HER2_status/Stage/Grade 七列

输出 (写入 work_dir):
    results.csv                 每例一行: 三个分数 + QC
    embeddings/{SID}.npy        Phikon-v2 嵌入 (断点续跑缓存)
    tiles/{SID}/*.jpeg          瓦片 (断点续跑缓存)
    reports/{SID}.pdf           每例报告
"""
import os
import sys
import argparse
import time

# 允许直接运行 (python l2_run.py) 时找到包
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from l2_inference.pipeline import L2Pipeline          # noqa: E402
from l2_inference.config import PACKAGE_NAME, VERSION  # noqa: E402


def verify_weights():
    """启动前校验权重 sha256 (与 WEIGHTS_MANIFEST.json 比对)。"""
    import json, hashlib
    from l2_inference.config import MANIFEST, WEIGHTS_DIR
    if not os.path.exists(MANIFEST):
        print('[WARN] 未找到 WEIGHTS_MANIFEST.json, 跳过权重校验')
        return True
    manifest = json.load(open(MANIFEST, encoding='utf-8'))
    ok, n = True, 0
    for rel, expect in manifest['files'].items():
        p = os.path.join(WEIGHTS_DIR, rel.replace('/', os.sep))
        if not os.path.isfile(p):
            print(f'[FAIL] 权重缺失: {rel}')
            ok = False
            continue
        h = hashlib.sha256()
        with open(p, 'rb') as f:
            for chunk in iter(lambda: f.read(1 << 22), b''):
                h.update(chunk)
        if h.hexdigest() != expect:
            print(f'[FAIL] 权重哈希不符: {rel}')
            ok = False
        n += 1
    print(f'[L2] 权重校验: {n} 个文件 {"全部通过" if ok else "存在异常"}')
    return ok


def main():
    ap = argparse.ArgumentParser(description=PACKAGE_NAME)
    ap.add_argument('--slides_dir', required=True)
    ap.add_argument('--clinical_csv', default=None)
    ap.add_argument('--work_dir', required=True)
    ap.add_argument('--models', default='all',
                    help='all | 逗号分隔: image,fusion,clinical')
    ap.add_argument('--device', default='auto', choices=['auto', 'cpu', 'cuda'])
    ap.add_argument('--batch_size', type=int, default=None)
    ap.add_argument('--no_resume', action='store_true')
    ap.add_argument('--skip_weight_check', action='store_true')
    args = ap.parse_args()

    print('=' * 64)
    print(f'{PACKAGE_NAME}  v{VERSION}')
    print(f'开始时间: {time.strftime("%Y-%m-%d %H:%M:%S")}')
    print('=' * 64)

    if not args.skip_weight_check:
        if not verify_weights():
            print('[ABORT] 权重校验失败, 请重新部署权重文件。')
            sys.exit(1)

    pipe = L2Pipeline(work_dir=args.work_dir,
                      slides_dir=args.slides_dir,
                      clinical_csv=args.clinical_csv,
                      device=args.device,
                      batch_size=args.batch_size,
                      models=args.models)
    results_csv = pipe.run(skip_existing_results=not args.no_resume)

    print('\n' + '=' * 64)
    print(f'全部完成。结果文件: {results_csv}')
    print(f'结束时间: {time.strftime("%Y-%m-%d %H:%M:%S")}')
    print('=' * 64)


if __name__ == '__main__':
    main()
