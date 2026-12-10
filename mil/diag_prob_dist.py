"""Diagnostic: load trained model, run val set, print logit/probability distribution.
Run with: E:\work\HistoPrognostics-main\.venv_rocm\Scripts\python.exe diag_prob_dist.py
"""
import os
import sys
import numpy as np
import torch

sys.path.insert(0, r'E:\work\HistoPrognostics-main\mil')
from datasets_nmil import NMILDataset, NMILDataGenerator
from model_nmil import NMILArchitecture  # needed for unpickling

import pandas as pd

# ============================================================
# Config
# ============================================================
DIR_IMAGES = r'K:\data\extracted_tiles_front_20x'
EMBED_DIR = r'E:\work\HistoPrognostics-main\contrastive\data\embeddings_front_20x_phikon-v2'
PATIENT_SPLIT = r'K:\TCGA-BRCA\patient_set_split_800.xlsx'
CLINICAL_DATA = r'K:\TCGA-BRCA\clinical_data_800.xlsx'
MODEL_PATH = r'K:\TCGA-BRCA\mil\results_800\exp800_baseline\0_network_weights_best.pth'

# ============================================================
# Load model
# ============================================================
print(f'[1] Loading model: {MODEL_PATH}')
network = torch.load(MODEL_PATH, map_location='cuda', weights_only=False)
network.eval()
print(f'    Model loaded. Aggregation: {network.aggregation}')

# ============================================================
# Build val dataset
# ============================================================
print('[2] Building val dataset...')
wsi_df = pd.read_excel(PATIENT_SPLIT)
val_wsi = wsi_df.loc[wsi_df['Set'] == 'Val', 'WSI_OLD'].to_list()
print(f'    Val patients: {len(val_wsi)}')

dataset_val = NMILDataset(DIR_IMAGES, EMBED_DIR, val_wsi,
                          classes=['No_Recurrence', 'Recurrence'],
                          clinical_dataframe=CLINICAL_DATA,
                          data_augmentation=False,
                          channel_first=True,
                          only_images=True,
                          only_clinical=False,
                          clinical_parameters=['Age', 'Gender', 'ER_status'],
                          l2_normalize=True)

val_gen = NMILDataGenerator(dataset_val, batch_size=1, shuffle=False, max_instances=1000000)
print(f'    Val tiles: {dataset_val._total_tiles}, patients: {len(dataset_val.D)}')

# ============================================================
# Run inference
# ============================================================
print('[3] Running inference on val set...')
logits_all = []
labels_all = []
n_tiles_per_patient = []

with torch.no_grad():
    for i, (X, Y, clinical_data, region_info) in enumerate(val_gen):
        X_t = torch.tensor(X).cuda().float()
        clin_t = torch.tensor(clinical_data).cuda().float()
        reg_t = torch.tensor(region_info).cuda().float()

        Yhat, _ = network(X_t, clin_t, reg_t)
        logits_all.append(Yhat.cpu().numpy())
        labels_all.append(Y)
        n_tiles_per_patient.append(X.shape[0])

        if (i + 1) % 20 == 0:
            print(f'    Processed {i+1}/{len(val_gen)} patients...')

logits_all = np.array(logits_all).reshape(-1, 2)
labels_all = np.array(labels_all).reshape(-1, 2)
Y_mono = np.argmax(labels_all, 1)

print(f'\n[4] Results: {logits_all.shape[0]} patients')
print(f'    Labels: {np.sum(Y_mono == 0)} No_Recurrence, {np.sum(Y_mono == 1)} Recurrence')

# ============================================================
# Logit distribution analysis
# ============================================================
print('\n' + '=' * 70)
print('LOGIT DISTRIBUTION (raw network output)')
print('=' * 70)
print(f'  logit[0] (No_Recurrence): mean={logits_all[:,0].mean():.4f}, '
      f'std={logits_all[:,0].std():.4f}, min={logits_all[:,0].min():.4f}, max={logits_all[:,0].max():.4f}')
print(f'  logit[1] (Recurrence):    mean={logits_all[:,1].mean():.4f}, '
      f'std={logits_all[:,1].std():.4f}, min={logits_all[:,1].min():.4f}, max={logits_all[:,1].max():.4f}')
print(f'  logit[1] - logit[0]:      mean={(logits_all[:,1]-logits_all[:,0]).mean():.4f}, '
      f'std={(logits_all[:,1]-logits_all[:,0]).std():.4f}')

# Softmax probabilities
exp_logits = np.exp(logits_all - logits_all.max(axis=1, keepdims=True))
probs = exp_logits / exp_logits.sum(axis=1, keepdims=True)
print('\n' + '=' * 70)
print('SOFTMAX PROBABILITY DISTRIBUTION')
print('=' * 70)
print(f'  P(Recurrence):  mean={probs[:,1].mean():.4f}, std={probs[:,1].std():.4f}, '
      f'min={probs[:,1].min():.4f}, max={probs[:,1].max():.4f}')
print(f'  P(No_Recur):    mean={probs[:,0].mean():.4f}, std={probs[:,0].std():.4f}')

# Histogram of P(Recurrence)
print('\n  P(Recurrence) histogram:')
bins = [0, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
hist, _ = np.histogram(probs[:, 1], bins=bins)
for i in range(len(hist)):
    bar = '#' * hist[i]
    print(f'    [{bins[i]:.2f}, {bins[i+1]:.2f}): {hist[i]:3d} {bar}')

# Separate by true label
print('\n  P(Recurrence) by true label:')
p_pos = probs[Y_mono == 1, 1]
p_neg = probs[Y_mono == 0, 1]
print(f'    True Recurrence (n={len(p_pos)}):    mean={p_pos.mean():.4f}, std={p_pos.std():.4f}, '
      f'min={p_pos.min():.4f}, max={p_pos.max():.4f}')
print(f'    True No_Recurrence (n={len(p_neg)}): mean={p_neg.mean():.4f}, std={p_neg.std():.4f}, '
      f'min={p_neg.min():.4f}, max={p_neg.max():.4f}')

# ============================================================
# Threshold analysis on logits vs probabilities
# ============================================================
print('\n' + '=' * 70)
print('THRESHOLD SCAN COMPARISON')
print('=' * 70)

from sklearn.metrics import balanced_accuracy_score, cohen_kappa_score

# Scan on raw logits (what current code does)
print('\n  [A] Threshold scan on RAW LOGITS (current code behavior):')
best_ba_logit, best_t_logit = 0, 0
for t_int in range(1, 100):
    t = t_int / 100.0
    pred = (logits_all[:, 1] >= t).astype(int)
    if len(np.unique(pred)) < 2:
        continue
    ba = balanced_accuracy_score(Y_mono, pred)
    k2 = cohen_kappa_score(Y_mono, pred, weights='quadratic')
    if ba > best_ba_logit:
        best_ba_logit = ba
        best_t_logit = t
        best_k2_logit = k2
print(f'    Best: thr={best_t_logit:.2f}, BA={best_ba_logit:.4f}, k2={best_k2_logit:.4f}')
print(f'    Note: logits range [{logits_all[:,1].min():.3f}, {logits_all[:,1].max():.3f}]')
print(f'    Fraction of logits[1] in [0.01, 0.99]: '
      f'{np.mean((logits_all[:,1] >= 0.01) & (logits_all[:,1] <= 0.99)):.3f}')

# Scan on softmax probabilities (correct approach)
print('\n  [B] Threshold scan on SOFTMAX PROBABILITIES:')
best_ba_prob, best_t_prob = 0, 0
for t_int in range(1, 100):
    t = t_int / 100.0
    pred = (probs[:, 1] >= t).astype(int)
    if len(np.unique(pred)) < 2:
        continue
    ba = balanced_accuracy_score(Y_mono, pred)
    k2 = cohen_kappa_score(Y_mono, pred, weights='quadratic')
    if ba > best_ba_prob:
        best_ba_prob = ba
        best_t_prob = t
        best_k2_prob = k2
print(f'    Best: thr={best_t_prob:.2f}, BA={best_ba_prob:.4f}, k2={best_k2_prob:.4f}')

# Argmax baseline
pred_argmax = np.argmax(logits_all, 1)
ba_argmax = balanced_accuracy_score(Y_mono, pred_argmax)
print(f'\n  [C] Argmax (default): BA={ba_argmax:.4f}, '
      f'predicted positive: {pred_argmax.sum()}/{len(pred_argmax)}')

# ============================================================
# AUC
# ============================================================
from sklearn.metrics import roc_auc_score
try:
    auc = roc_auc_score(Y_mono, probs[:, 1])
    print(f'\n  AUC (prob-based): {auc:.4f}')
except:
    print('\n  AUC: cannot compute')

print('\n[DONE]')
