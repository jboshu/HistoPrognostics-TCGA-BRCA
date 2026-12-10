# -*- coding: utf-8 -*-
"""End-to-end DICOM validation on a few CPTAC cases: tiles -> Phikon-v2 -> frozen image head.

Purpose: prove the DICOM adapter feeds the frozen pipeline the same kind of pixels it saw during
development, and check whether the resulting image scores behave like the collapsed distribution we
observed on TCGA (mean ~0.49, SD ~0.02-0.06). This is a plumbing check on a handful of cases, not a
statistical result — only 24 of the 60 downloaded slides contained usable tissue at all.
"""
import json
import os
import sys

import numpy as np
import torch

ROOT = r'E:\work\HistoPrognostics-main'
sys.path.insert(0, os.path.join(ROOT, r'L2_multicenter\inference_package'))

from l2_inference.config import EXPERIMENTS                                       # noqa: E402
from l2_inference.embed_extract import load_phikon_v2, extract_patient_embeddings   # noqa: E402
from l2_inference.scoring import MILScorer                                          # noqa: E402

TILE_ROOT = r'K:\TCGA-BRCA\cptac_brca\tiles'
# MILScorer expects a dict of {exp_name: cfg}; passing a list raises
# AttributeError on `self.experiments.items()` inside score_case.
IMAGE_ONLY = {k: v for k, v in EXPERIMENTS.items() if k == 'exp800_linear_adam'}


def main():
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print('device:', device, flush=True)

    cases = [d for d in sorted(os.listdir(TILE_ROOT))
             if os.path.isdir(os.path.join(TILE_ROOT, d))]
    # prefer cases with enough tiles for a stable mean-pool
    cases = [c for c in cases if len([f for f in os.listdir(os.path.join(TILE_ROOT, c))
                                      if f.lower().endswith(('.jpeg', '.jpg'))]) >= 1000]
    print(f'{len(cases)} cases with >=1000 tiles', flush=True)

    model, _ = load_phikon_v2(device)      # returns (model, embed_dim)
    scorer = MILScorer(device, experiments=IMAGE_ONLY)   # image arm only

    rows = []
    for c in cases:
        td = os.path.join(TILE_ROOT, c)
        try:
            emb, skipped = extract_patient_embeddings(model, td, device)
            if emb is None:
                print(f'  {c:26s} no tiles'); continue
            out = scorer.score_case(embedding=emb)
            # score_case returns {'image': {'score': .., 'folds': [..]}} for the image-only arm
            arm = out.get('image', out)
            score = arm.get('ensemble') if isinstance(arm, dict) else arm
            rows.append(dict(case=c, tiles=int(emb.shape[0]), skipped=skipped,
                             image_score=float(score) if score is not None else None))
            print(f'  {c:26s} tiles={emb.shape[0]:6d}  image={score:.4f}', flush=True)
        except Exception as e:
            print(f'  {c:26s} FAIL {type(e).__name__} {str(e)[:90]}', flush=True)

    p = os.path.join(TILE_ROOT, 'dicom_image_scores.json')
    json.dump(rows, open(p, 'w', encoding='utf-8'), indent=1)
    if rows:
        s = np.array([r['image_score'] for r in rows if r['image_score'] is not None])
        print(f'\nn={len(s)}  mean={s.mean():.4f}  sd={s.std():.4f}  '
              f'min={s.min():.4f}  max={s.max():.4f}')
        print('reference (TCGA internal test): mean 0.489, sd 0.058; external: mean ~0.49, sd 0.025')
    print('wrote', p)


if __name__ == '__main__':
    main()
