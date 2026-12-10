"""MIL 打分 — 与 l1_stage3_evaluate.py 的推理路径同源（冻结）。

流程（对每个病例）:
  1. 读取 Phikon-v2 嵌入 [N, 1024]
  2. L2 归一化 (datasets_nmil 的 l2_normalize=True 逻辑)
  3. 送入每个 fold 的网络: mean 聚合 -> 线性分类头 -> softmax[1]
  4. 5 折取均值 -> P(复发)

三个实验 (与 l1_stage3 EXPERIMENTS 一致):
  image    = exp800_linear_adam       (only_images=True)
  fusion   = exp800_clinical_adam     (only_images=False, only_clinical=False, CLIN7)
  clinical = exp800_clinical_only_auc (only_clinical=True, CLIN7)
"""
import os
import sys
import numpy as np
import torch

from .config import (EXPERIMENTS, N_FOLDS, CLASSES, CKPT_DIR, MODULE_DIR,
                     L2_NORMALIZE, MAX_INSTANCES)
from . import clinical_coding

# torch.load 反序列化 NMILArchitecture 需要顶层可导入 model_nmil
if MODULE_DIR not in sys.path:
    sys.path.insert(0, MODULE_DIR)


class MILScorer:
    def __init__(self, device, ckpt_dir=None, experiments=None):
        self.device = device
        self.ckpt_dir = ckpt_dir or CKPT_DIR
        self.experiments = experiments or EXPERIMENTS
        self.nets = {}   # (exp_name, fold) -> net
        self._load_all()

    def _load_all(self):
        for exp in self.experiments:
            for fold in range(N_FOLDS):
                wpath = os.path.join(self.ckpt_dir, exp,
                                     f'{fold}_network_weights_best.pth')
                if not os.path.isfile(wpath):
                    raise FileNotFoundError(f'缺少 checkpoint: {wpath}')
                net = torch.load(wpath, map_location=self.device,
                                 weights_only=False)
                net = net.to(self.device).eval()
                self.nets[(exp, fold)] = net
        print(f'[L2] 已加载 {len(self.nets)} 个 checkpoint '
              f'({len(self.experiments)} 实验 x {N_FOLDS} 折) -> {self.device}')

    # -------------------------------------------------- 特征预处理
    def _prep_features(self, embedding):
        """L2 归一化 + 转 tensor。复现 datasets_nmil l2_normalize 逻辑。"""
        X = np.array(embedding).astype('float32')
        # 与 NMILDataGenerator 一致: 瓦片数 <4 时复制自身 (mean 聚合下结果不变)
        if X.shape[0] < 4:
            X = np.concatenate([X, X], axis=0)
        if X.shape[0] > MAX_INSTANCES:
            idx = np.random.RandomState(0).choice(X.shape[0], MAX_INSTANCES,
                                                  replace=False)
            X = X[idx]
        if L2_NORMALIZE:
            norms = np.linalg.norm(X, axis=-1, keepdims=True)
            norms = np.maximum(norms, 1e-8)
            X = X / norms
        return torch.tensor(X).to(self.device).float()

    # -------------------------------------------------- 单实验单折
    def _forward_one(self, net, X, clinical_vec):
        cd = torch.tensor(clinical_vec, dtype=torch.float32).to(self.device)
        n = 0 if X is None else X.shape[0]
        ri = torch.zeros(n, dtype=torch.float32).to(self.device)
        with torch.no_grad():
            Yhat, _ = net(X, cd, ri)
            p = torch.softmax(Yhat, dim=0)[1].item()
        return p

    # -------------------------------------------------- 单病例打分
    def score_case(self, embedding=None, clinical_row=None):
        """返回 {tag: {'folds': [5 个 P], 'ensemble': float}}。

        embedding: [N,1024] ndarray 或 None (clinical-only 可无)
        clinical_row: dict (含 CLIN7 字段) 或 None (image-only 可无)
        """
        result = {}
        X = self._prep_features(embedding) if embedding is not None else None

        for exp, cfg in self.experiments.items():
            only_images = cfg['only_images']
            only_clinical = cfg['only_clinical']
            clin_params = cfg['clinical']

            # 临床向量
            if only_images:
                clinical_vec = [0.0] * len(clin_params)   # 不使用，占位
            else:
                if clinical_row is None:
                    raise ValueError(f'{cfg["tag"]} 需要临床变量，但未提供 clinical CSV')
                clinical_vec = clinical_coding.encode_row(clinical_row, clin_params)

            folds = []
            for fold in range(N_FOLDS):
                net = self.nets[(exp, fold)]
                if only_clinical:
                    p = self._forward_one(net, None, clinical_vec)
                else:
                    if X is None:
                        raise ValueError(f'{cfg["tag"]} 需要图像嵌入，但缺失')
                    p = self._forward_one(net, X, clinical_vec)
                folds.append(p)

            result[cfg['tag']] = {
                'folds': folds,
                'ensemble': float(np.mean(folds)),
            }
        return result

    def release(self):
        self.nets.clear()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
