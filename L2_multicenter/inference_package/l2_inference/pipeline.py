"""L2 离线推理管线编排 — WSI -> 瓦片 -> 嵌入 -> 打分 -> QC -> 报告。

断点续跑: 已有 >50 瓦片的病例跳过切块; 已有 .npy 的病例跳过嵌入提取。
"""
import os
import re
import time
import glob
import numpy as np

from .config import TILE, EMBED
from .tile_extract import TileExtractor, validate_wsi_file
from .embed_extract import load_phikon_v2, extract_patient_embeddings, build_transform
from .scoring import MILScorer
from .clinical_coding import load_clinical_csv, get_clinical_row
from .qc import compute_qc

TCGA_PAT = re.compile(r'(TCGA-[0-9A-Z]{2}-[0-9A-Z]{4})')
SLIDE_EXTS = ('.svs', '.ndpi', '.mrxs', '.tif', '.tiff')


def find_slides(slides_dir):
    """递归查找切片文件，返回 [(case_id, path)]。
    TCGA 命名取病人条码；否则用文件名主干。每个 case_id 优先选 01Z-DX1 主切片。
    """
    cands = {}
    for p in glob.glob(os.path.join(slides_dir, '**', '*'), recursive=True):
        if not os.path.isfile(p):
            continue
        if not p.lower().endswith(SLIDE_EXTS):
            continue
        base = os.path.basename(p)
        m = TCGA_PAT.search(base)
        cid = m.group(1) if m else os.path.splitext(base)[0]
        rank = 0
        if '-01Z-' in base and 'DX1' in base:
            rank = 2
        elif '-01Z-' in base:
            rank = 1
        if cid not in cands or rank > cands[cid][0]:
            cands[cid] = (rank, p)
    return sorted((cid, p) for cid, (r, p) in cands.items())


def pick_device(device_arg='auto'):
    import torch
    if device_arg == 'cpu':
        return torch.device('cpu')
    if device_arg == 'cuda' or (device_arg == 'auto' and torch.cuda.is_available()):
        return torch.device('cuda')
    return torch.device('cpu')


class L2Pipeline:
    def __init__(self, work_dir, slides_dir, clinical_csv=None,
                 device='auto', batch_size=None, models='all', log=print):
        self.work_dir = os.path.abspath(work_dir)
        self.slides_dir = slides_dir
        self.device = pick_device(device)
        self.batch_size = batch_size or EMBED['batch_size']
        self.log = log
        self.tiles_dir = os.path.join(self.work_dir, 'tiles')
        self.emb_dir = os.path.join(self.work_dir, 'embeddings')
        self.report_dir = os.path.join(self.work_dir, 'reports')
        for d in (self.tiles_dir, self.emb_dir, self.report_dir):
            os.makedirs(d, exist_ok=True)

        self.clinical_df = load_clinical_csv(clinical_csv) if clinical_csv else None

        # 需要的模型子集
        from .config import EXPERIMENTS
        if models == 'all':
            self.exps = EXPERIMENTS
        else:
            want = set(models.split(','))
            self.exps = {k: v for k, v in EXPERIMENTS.items() if v['tag'] in want}
        self.need_image = any(not v['only_clinical'] for v in self.exps.values())
        self.need_clinical = any(not v['only_images'] for v in self.exps.values())

        self.extractor = TileExtractor()
        self.transform = build_transform()
        self.phikon = None
        self.scorer = MILScorer(self.device, experiments=self.exps)

    # ------------------------------------------------ 各阶段
    def _ensure_phikon(self):
        if self.phikon is None and self.need_image:
            self.phikon, _ = load_phikon_v2(self.device)

    def _tile_case(self, cid, slide_path):
        out = os.path.join(self.tiles_dir, cid)
        n, coords, tissue_ratio = self.extractor.extract(slide_path, out,
                                                         skip_existing=True)
        return n, out, tissue_ratio

    def _embed_case(self, cid, tile_dir):
        npy = os.path.join(self.emb_dir, cid + '.npy')
        if os.path.exists(npy):
            return np.load(npy), 0
        self._ensure_phikon()
        emb, n_skip = extract_patient_embeddings(self.phikon, tile_dir,
                                                 self.device, self.batch_size,
                                                 self.transform)
        if emb is None or len(emb) == 0:
            return None, n_skip
        np.save(npy, emb)
        return emb, n_skip

    # ------------------------------------------------ 主循环
    def run(self, skip_existing_results=True):
        import pandas as pd
        from .report import results_to_csv, case_pdf
        slides = find_slides(self.slides_dir)
        self.log(f'[L2] 发现 {len(slides)} 张切片 (病例去重后)')

        results_csv = os.path.join(self.work_dir, 'results.csv')
        done = set()
        rows = []
        if skip_existing_results and os.path.exists(results_csv):
            prev = pd.read_csv(results_csv)
            rows = prev.to_dict('records')
            done = set(prev.loc[prev['status'] == 'ok', 'SID'].astype(str))
            self.log(f'[L2] 断点续跑: 已完成 {len(done)} 例')
        for i, (cid, slide_path) in enumerate(slides):
            t0 = time.time()
            row = {'SID': cid, 'slide': os.path.basename(slide_path)}
            try:
                if cid in done:
                    continue
                ok, reason = validate_wsi_file(slide_path)
                if not ok:
                    row.update(status='file_invalid', qc_flags=reason)
                    rows.append(row)
                    self.log(f'[{i+1}/{len(slides)}] {cid}: 文件无效 {reason}')
                    continue

                # 1) 切块
                n_tiles, tile_dir, tissue_ratio = self._tile_case(cid, slide_path)
                if n_tiles == 0:
                    row.update(status='no_tiles', n_tiles=0,
                               qc_flags='NO_TILES')
                    rows.append(row)
                    self.log(f'[{i+1}/{len(slides)}] {cid}: 无组织瓦片')
                    continue

                # 2) 嵌入
                emb = None
                if self.need_image:
                    emb, n_skip = self._embed_case(cid, tile_dir)
                    if emb is None:
                        row.update(status='embed_failed', n_tiles=n_tiles)
                        rows.append(row)
                        continue

                # 3) 临床
                clin_row = get_clinical_row(self.clinical_df, cid)
                if self.need_clinical and clin_row is None:
                    row.update(status='clinical_missing', n_tiles=n_tiles,
                               qc_flags='CLINICAL_ROW_MISSING')
                    rows.append(row)
                    self.log(f'[{i+1}/{len(slides)}] {cid}: clinical.csv 缺该行')
                    continue

                # 4) 打分
                scores = self.scorer.score_case(
                    embedding=emb,
                    clinical_row=clin_row if self.need_clinical else None)

                # 5) QC
                qc = compute_qc(n_tiles, tissue_ratio, embedding=emb, scores=scores)
                row.update({
                    'n_tiles': n_tiles,
                    'tissue_ratio': tissue_ratio,
                    'image_score': scores.get('image', {}).get('ensemble'),
                    'fusion_score': scores.get('fusion', {}).get('ensemble'),
                    'clinical_score': scores.get('clinical', {}).get('ensemble'),
                    'image_fold_std': (np.std(scores['image']['folds'])
                                       if 'image' in scores else None),
                    'fusion_fold_std': (np.std(scores['fusion']['folds'])
                                        if 'fusion' in scores else None),
                    'clinical_fold_std': (np.std(scores['clinical']['folds'])
                                          if 'clinical' in scores else None),
                    'qc_flags': ';'.join(qc['flags']) if qc['flags'] else '',
                    'status': 'ok',
                    'seconds': round(time.time() - t0, 1),
                })
                # 6) 单例 PDF
                case_pdf(row, os.path.join(self.report_dir, f'{cid}.pdf'))
                self.log(f'[{i+1}/{len(slides)}] {cid}: tiles={n_tiles} '
                         f'img={row["image_score"]} fus={row["fusion_score"]} '
                         f'cln={row["clinical_score"]} ({row["seconds"]}s)')
            except Exception as e:
                row.update(status='error', qc_flags=str(e)[:200])
                self.log(f'[{i+1}/{len(slides)}] {cid}: ERROR {e}')
            rows.append(row)
            # 增量落盘
            results_to_csv(rows, results_csv + '.tmp')
            if os.path.exists(results_csv):
                os.replace(results_csv, results_csv + '.bak')
            os.replace(results_csv + '.tmp', results_csv)

        self.log(f'[L2] 完成。结果: {results_csv}')
        return results_csv
