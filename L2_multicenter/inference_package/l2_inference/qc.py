"""QC 模块 — 外部验证必需的切片/特征质量指标。

指标:
  * n_tiles            瓦片数 (<100 警告)
  * tissue_ratio       缩略图组织占比 (<0.05 警告)
  * emb_norm_mean/std  嵌入 L2 范数统计 (Phikon-v2 CLS 正常约 1~100)
  * score_std          5 折打分标准差 (过大提示不稳定)
  * in_range           分数是否落在内部测试集分布范围内 (参考)
"""
import os
import json
import numpy as np

from .config import QC, PKG_ROOT

_REF_PATH = os.path.join(PKG_ROOT, 'acceptance', 'internal_reference.json')
_ref = None


def _load_ref():
    global _ref
    if _ref is None and os.path.exists(_REF_PATH):
        with open(_REF_PATH, encoding='utf-8') as f:
            _ref = json.load(f).get('ranges', {})
    return _ref or {}


def compute_qc(n_tiles, tissue_ratio, embedding=None, scores=None):
    """汇总 QC 指标与警告。"""
    flags = []
    if n_tiles < QC['min_tiles_warn']:
        flags.append(f'TILES_LOW({n_tiles}<{QC["min_tiles_warn"]})')
    if tissue_ratio is not None and tissue_ratio < QC['min_tissue_ratio']:
        flags.append(f'TISSUE_LOW({tissue_ratio:.3f})')

    qc = {
        'n_tiles': int(n_tiles),
        'tissue_ratio': None if tissue_ratio is None else round(float(tissue_ratio), 4),
        'emb_norm_mean': None, 'emb_norm_std': None,
        'flags': flags,
    }
    if embedding is not None and len(embedding):
        norms = np.linalg.norm(embedding, axis=-1)
        qc['emb_norm_mean'] = round(float(norms.mean()), 3)
        qc['emb_norm_std'] = round(float(norms.std()), 3)

    if scores:
        for tag, sd in scores.items():
            ref = _load_ref().get(tag)
            if ref and not (ref['min'] <= sd['ensemble'] <= ref['max']):
                flags.append(f'SCORE_OUT_OF_INTERNAL_RANGE({tag})')
            qc[f'score_std_{tag}'] = round(float(np.std(sd['folds'])), 5)
    return qc
