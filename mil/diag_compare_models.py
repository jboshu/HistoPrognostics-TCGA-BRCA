"""Quick diagnostic: load NEW baseline model, check logit/prob distribution."""
import os, sys, numpy as np, torch, pandas as pd

sys.path.insert(0, r'E:\work\HistoPrognostics-main\mil')
from datasets_nmil import NMILDataset, NMILDataGenerator
from model_nmil import NMILArchitecture

DIR_IMAGES = r'K:\data\extracted_tiles_front_20x'
EMBED_DIR = r'E:\work\HistoPrognostics-main\contrastive\data\embeddings_front_20x_phikon-v2'
PATIENT_SPLIT = r'K:\TCGA-BRCA\patient_set_split_800.xlsx'
CLINICAL_DATA = r'K:\TCGA-BRCA\clinical_data_800.xlsx'
MODEL_PATH = r'K:\TCGA-BRCA\mil\results_800\exp800_baseline\0_network_weights_best.pth'

print('[1] Loading model...')
network = torch.load(MODEL_PATH, map_location='cuda', weights_only=False)
network.eval()

print('[2] Building val dataset...')
wsi_df = pd.read_excel(PATIENT_SPLIT)
val_wsi = wsi_df.loc[wsi_df['Set'] == 'Val', 'WSI_OLD'].to_list()
dataset_val = NMILDataset(DIR_IMAGES, EMBED_DIR, val_wsi,
                          classes=['No_Recurrence', 'Recurrence'],
                          clinical_dataframe=CLINICAL_DATA,
                          data_augmentation=False, channel_first=True,
                          only_images=True, only_clinical=False,
                          clinical_parameters=['Age', 'Gender', 'ER_status'],
                          l2_normalize=True)
val_gen = NMILDataGenerator(dataset_val, batch_size=1, shuffle=False, max_instances=1000000)

print('[3] Running inference...')
logits_all, labels_all = [], []
with torch.no_grad():
    for i, (X, Y, cd, ri) in enumerate(val_gen):
        Xt = torch.tensor(X).cuda().float()
        ct = torch.tensor(cd).cuda().float()
        rt = torch.tensor(ri).cuda().float()
        Yh, _ = network(Xt, ct, rt)
        logits_all.append(Yh.cpu().numpy())
        labels_all.append(Y)

logits_all = np.array(logits_all).reshape(-1, 2)
Y_mono = np.argmax(np.array(labels_all).reshape(-1, 2), 1)

exp_l = np.exp(logits_all - logits_all.max(axis=1, keepdims=True))
probs = exp_l / exp_l.sum(axis=1, keepdims=True)

print(f'\n[4] NEW model (after fix) - {logits_all.shape[0]} val patients')
print(f'    logit[0]: mean={logits_all[:,0].mean():.4f}, std={logits_all[:,0].std():.4f}, '
      f'range=[{logits_all[:,0].min():.4f}, {logits_all[:,0].max():.4f}]')
print(f'    logit[1]: mean={logits_all[:,1].mean():.4f}, std={logits_all[:,1].std():.4f}, '
      f'range=[{logits_all[:,1].min():.4f}, {logits_all[:,1].max():.4f}]')
print(f'    P(Recur): mean={probs[:,1].mean():.4f}, std={probs[:,1].std():.4f}, '
      f'range=[{probs[:,1].min():.4f}, {probs[:,1].max():.4f}]')

p_pos = probs[Y_mono == 1, 1]
p_neg = probs[Y_mono == 0, 1]
print(f'    P(Recur|true=Yes):  mean={p_pos.mean():.4f}, std={p_pos.std():.4f}')
print(f'    P(Recur|true=No):   mean={p_neg.mean():.4f}, std={p_neg.std():.4f}')
print(f'    Separation (mean diff): {abs(p_pos.mean() - p_neg.mean()):.4f}')

from sklearn.metrics import roc_auc_score
try:
    auc = roc_auc_score(Y_mono, probs[:, 1])
    print(f'    AUC: {auc:.4f}')
except:
    pass

# Threshold scan on probs
from sklearn.metrics import balanced_accuracy_score, cohen_kappa_score
best_ba, best_t = 0, 0.5
for t_int in range(1, 100):
    t = t_int / 100.0
    pred = (probs[:, 1] >= t).astype(int)
    if len(np.unique(pred)) < 2:
        continue
    ba = balanced_accuracy_score(Y_mono, pred)
    k2 = cohen_kappa_score(Y_mono, pred, weights='quadratic')
    if ba > best_ba:
        best_ba = ba
        best_t = t
        best_k2 = k2
print(f'\n    Best prob threshold: {best_t:.2f} -> BA={best_ba:.4f}, k2={best_k2:.4f}')

# Compare with OLD model
OLD_PATH = r'K:\TCGA-BRCA\mil\results_800_old_backup\exp800_baseline\0_network_weights_best.pth'
if os.path.isfile(OLD_PATH):
    print('\n[5] OLD model (before fix) comparison:')
    net_old = torch.load(OLD_PATH, map_location='cuda', weights_only=False)
    net_old.eval()
    logits_old = []
    with torch.no_grad():
        for i, (X, Y, cd, ri) in enumerate(val_gen):
            Xt = torch.tensor(X).cuda().float()
            ct = torch.tensor(cd).cuda().float()
            rt = torch.tensor(ri).cuda().float()
            Yh, _ = net_old(Xt, ct, rt)
            logits_old.append(Yh.cpu().numpy())
    logits_old = np.array(logits_old).reshape(-1, 2)
    exp_o = np.exp(logits_old - logits_old.max(axis=1, keepdims=True))
    probs_o = exp_o / exp_o.sum(axis=1, keepdims=True)
    print(f'    logit[0]: mean={logits_old[:,0].mean():.4f}, std={logits_old[:,0].std():.4f}')
    print(f'    logit[1]: mean={logits_old[:,1].mean():.4f}, std={logits_old[:,1].std():.4f}')
    print(f'    P(Recur): mean={probs_o[:,1].mean():.4f}, std={probs_o[:,1].std():.4f}')
else:
    print(f'\n[5] Old model not found at {OLD_PATH}')

print('\n[DONE]')
