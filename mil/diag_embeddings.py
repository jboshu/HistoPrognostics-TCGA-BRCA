"""Diagnostic: analyze quality of mean-pooled Phikon-v2 embeddings for
the 800-patient TCGA-BRCA recurrence prediction task.

Performs: t-SNE/UMAP visualization, linear probe, KNN probe,
embedding statistics, and per-dimension signal strength test.

Run with:
    E:\work\HistoPrognostics-main\.venv_rocm\Scripts\python.exe diag_embeddings.py
"""
import argparse
import os
import time
import warnings
from io import StringIO

import numpy as np
import pandas as pd

warnings.filterwarnings('ignore', category=FutureWarning)


# ============================================================
# Argument parsing
# ============================================================
def parse_args():
    p = argparse.ArgumentParser(
        description='Diagnostic analysis of mean-pooled Phikon-v2 embeddings')
    p.add_argument('--embed_dir', type=str,
                   default=r'E:\work\HistoPrognostics-main\contrastive\data\embeddings_front_20x_phikon-v2',
                   help='Directory containing per-patient .npy embedding files')
    p.add_argument('--clinical_data', type=str,
                   default=r'K:\TCGA-BRCA\clinical_data_800.xlsx',
                   help='Clinical data Excel with recurrence column')
    p.add_argument('--patient_split', type=str,
                   default=r'K:\TCGA-BRCA\patient_set_split_800.xlsx',
                   help='Patient split Excel with WSI_OLD and Set columns')
    p.add_argument('--output_dir', type=str,
                   default=r'K:\TCGA-BRCA\mil\results_800\diag_embeddings',
                   help='Output directory for plots and summary')
    p.add_argument('--l2_normalize', action='store_true', default=True,
                   help='L2-normalize tile embeddings before mean pooling (default: True)')
    p.add_argument('--no_l2_normalize', dest='l2_normalize', action='store_false',
                   help='Disable L2 normalization')
    return p.parse_args()


# ============================================================
# Output capture: print to console AND accumulate for summary file
# ============================================================
class TeeWriter:
    """Captures all output to a buffer while also printing to stdout."""
    def __init__(self):
        self.buffer = StringIO()

    def write(self, text=''):
        print(text)
        self.buffer.write(str(text) + '\n')

    def flush(self):
        pass

    def get_text(self):
        return self.buffer.getvalue()


# ============================================================
# Data loading
# ============================================================
def load_data(args, out):
    """Load embeddings, labels, and split info. Return aligned arrays."""
    out.write('=' * 70)
    out.write('[1] LOADING DATA')
    out.write('=' * 70)

    # Load clinical data and patient split
    clinical_df = pd.read_excel(args.clinical_data)
    split_df = pd.read_excel(args.patient_split)
    out.write(f'    Clinical data: {len(clinical_df)} rows, columns: {list(clinical_df.columns)}')
    out.write(f'    Patient split: {len(split_df)} rows, columns: {list(split_df.columns)}')
    out.write(f'    Split distribution:\n{split_df["Set"].value_counts().to_string()}')

    # Recurrence distribution
    out.write(f'\n    Recurrence distribution (clinical):')
    out.write(f'{clinical_df["recurrence"].value_counts().to_string()}')

    # Get list of .npy files available
    npy_files = {f.replace('.npy', '') for f in os.listdir(args.embed_dir) if f.endswith('.npy')}
    out.write(f'    Embedding files found: {len(npy_files)}')

    # Build patient list with labels and split assignment
    sids = []
    labels = []
    splits = []
    n_tiles_list = []
    skipped_no_emb = 0
    skipped_no_label = 0

    for _, row in split_df.iterrows():
        sid = str(row['WSI_OLD'])
        set_name = str(row['Set'])

        # Check embedding exists
        if sid not in npy_files:
            skipped_no_emb += 1
            continue

        # Look up recurrence label (same logic as datasets_nmil.py)
        patient_row = clinical_df.loc[clinical_df['patient_id'] == sid]
        if len(patient_row) == 0:
            try:
                patient_row = clinical_df.loc[clinical_df['SID'] == int(sid)]
            except Exception:
                pass
        if len(patient_row) == 0:
            skipped_no_label += 1
            continue

        rec_val = str(patient_row['recurrence'].item())
        if rec_val not in ('Yes', 'No'):
            skipped_no_label += 1
            continue

        label = 1 if rec_val == 'Yes' else 0
        sids.append(sid)
        labels.append(label)
        splits.append(set_name)

    out.write(f'\n    Patients matched: {len(sids)}')
    out.write(f'    Skipped (no embedding): {skipped_no_emb}')
    out.write(f'    Skipped (no label): {skipped_no_label}')
    out.write(f'    Class balance: No={labels.count(0)}, Yes={labels.count(1)}')

    # Load and mean-pool embeddings
    out.write(f'\n    Loading and mean-pooling embeddings...')
    embeddings = []
    for i, sid in enumerate(sids):
        npy_path = os.path.join(args.embed_dir, sid + '.npy')
        tiles = np.load(npy_path).astype(np.float32)  # shape: [n_tiles, 1024]
        n_tiles_list.append(tiles.shape[0])

        # L2-normalize individual tiles (as done in the training pipeline)
        if args.l2_normalize:
            norms = np.linalg.norm(tiles, axis=-1, keepdims=True)
            norms = np.maximum(norms, 1e-8)
            tiles = tiles / norms

        # Mean pool across tiles -> [1024]
        mean_vec = tiles.mean(axis=0)
        embeddings.append(mean_vec)

        if (i + 1) % 100 == 0:
            out.write(f'    ... loaded {i + 1}/{len(sids)} patients')

    embeddings = np.array(embeddings, dtype=np.float32)  # [N, 1024]
    labels = np.array(labels, dtype=np.int32)
    splits = np.array(splits)
    n_tiles_list = np.array(n_tiles_list)

    out.write(f'\n    Embedding matrix shape: {embeddings.shape}')
    out.write(f'    Tiles per patient: mean={n_tiles_list.mean():.1f}, '
              f'min={n_tiles_list.min()}, max={n_tiles_list.max()}, '
              f'median={np.median(n_tiles_list):.0f}')
    out.write(f'    L2 normalization applied: {args.l2_normalize}')

    return embeddings, labels, splits, sids, n_tiles_list


# ============================================================
# A. t-SNE / UMAP visualization
# ============================================================
def run_visualization(embeddings, labels, output_dir, out):
    out.write('')
    out.write('=' * 70)
    out.write('[A] t-SNE / UMAP VISUALIZATION')
    out.write('=' * 70)

    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    n_pos = labels.sum()
    n_neg = len(labels) - n_pos

    fig, axes = plt.subplots(2, 2, figsize=(16, 14))
    fig.suptitle('Mean-Pooled Phikon-v2 Embeddings: Recurrence Status', fontsize=14)

    # --- t-SNE ---
    out.write('    Running t-SNE (perplexity=30)...')
    t0 = time.time()
    from sklearn.manifold import TSNE
    perplexity = min(30, len(labels) - 1)
    tsne = TSNE(n_components=2, perplexity=perplexity, random_state=42,
                n_iter=1000, init='pca', learning_rate='auto')
    emb_tsne = tsne.fit_transform(embeddings)
    out.write(f'    t-SNE done in {time.time() - t0:.1f}s')

    # Plot t-SNE (two panels: same data, different emphasis)
    for ax_idx, ax in enumerate([axes[0, 0], axes[0, 1]]):
        for cls_val, cls_label, cls_color in [(0, f'No Recurrence (n={n_neg})', '#3498db'),
                                               (1, f'Recurrence (n={n_pos})', '#e74c3c')]:
            mask = labels == cls_val
            ax.scatter(emb_tsne[mask, 0], emb_tsne[mask, 1],
                       c=cls_color, label=cls_label, alpha=0.6, s=20, edgecolors='none')
        ax.set_title(f't-SNE (perplexity={perplexity})' if ax_idx == 0 else 't-SNE (with outlines)')
        ax.legend(fontsize=9, markerscale=2)
        ax.set_xlabel('t-SNE dim 1')
        ax.set_ylabel('t-SNE dim 2')

    # Add outlines on right panel
    for cls_val, cls_color_edge in [(0, '#2471a3'), (1, '#c0392b')]:
        mask = labels == cls_val
        axes[0, 1].scatter(emb_tsne[mask, 0], emb_tsne[mask, 1],
                           facecolors='none', edgecolors=cls_color_edge,
                           s=40, linewidths=0.8, alpha=0.7)

    # --- UMAP ---
    has_umap = False
    try:
        import umap
        has_umap = True
    except ImportError:
        out.write('    UMAP not installed, skipping UMAP plots')

    if has_umap:
        out.write('    Running UMAP (n_neighbors=15)...')
        t0 = time.time()
        n_neighbors = min(15, len(labels) - 1)
        reducer = umap.UMAP(n_components=2, n_neighbors=n_neighbors,
                            min_dist=0.1, random_state=42)
        emb_umap = reducer.fit_transform(embeddings)
        out.write(f'    UMAP done in {time.time() - t0:.1f}s')

        for ax_idx, ax in enumerate([axes[1, 0], axes[1, 1]]):
            for cls_val, cls_label, cls_color in [(0, f'No Recurrence (n={n_neg})', '#3498db'),
                                                   (1, f'Recurrence (n={n_pos})', '#e74c3c')]:
                mask = labels == cls_val
                ax.scatter(emb_umap[mask, 0], emb_umap[mask, 1],
                           c=cls_color, label=cls_label, alpha=0.6, s=20, edgecolors='none')
            ax.set_title(f'UMAP (n_neighbors={n_neighbors})' if ax_idx == 0 else 'UMAP (with outlines)')
            ax.legend(fontsize=9, markerscale=2)
            ax.set_xlabel('UMAP dim 1')
            ax.set_ylabel('UMAP dim 2')

        # Add outlines on right panel
        for cls_val, cls_color_edge in [(0, '#2471a3'), (1, '#c0392b')]:
            mask = labels == cls_val
            axes[1, 1].scatter(emb_umap[mask, 0], emb_umap[mask, 1],
                               facecolors='none', edgecolors=cls_color_edge,
                               s=40, linewidths=0.8, alpha=0.7)
    else:
        # Fill UMAP panels with placeholder text
        for ax in [axes[1, 0], axes[1, 1]]:
            ax.text(0.5, 0.5, 'UMAP not available\n(pip install umap-learn)',
                    ha='center', va='center', fontsize=14, transform=ax.transAxes)
            ax.set_title('UMAP (not available)')

    plt.tight_layout()
    plot_path = os.path.join(output_dir, 'embedding_visualization.png')
    plt.savefig(plot_path, dpi=150, bbox_inches='tight')
    plt.close()
    out.write(f'    Saved: {plot_path}')


# ============================================================
# B. Linear probe (Logistic Regression)
# ============================================================
def run_linear_probe(embeddings, labels, splits, out):
    out.write('')
    out.write('=' * 70)
    out.write('[B] LINEAR PROBE (Logistic Regression)')
    out.write('=' * 70)

    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import StratifiedKFold
    from sklearn.metrics import roc_auc_score, balanced_accuracy_score, confusion_matrix

    # Standardize features for logistic regression
    from sklearn.preprocessing import StandardScaler

    # ---- Part 1: Train on Train, evaluate on Val and Test ----
    out.write('\n  --- Part 1: Predefined split evaluation ---')
    train_mask = splits == 'Train'
    val_mask = splits == 'Val'
    test_mask = splits == 'Test'

    scaler = StandardScaler()
    X_train = scaler.fit_transform(embeddings[train_mask])
    y_train = labels[train_mask]

    out.write(f'    Train: n={train_mask.sum()}, pos={y_train.sum()}, neg={len(y_train)-y_train.sum()}')

    # Use moderate regularization (C=1.0 default, but also try a range)
    best_auc_val = 0
    best_C = 1.0
    for C_val in [0.001, 0.01, 0.1, 1.0, 10.0]:
        clf = LogisticRegression(C=C_val, max_iter=2000, solver='lbfgs',
                                 class_weight='balanced', random_state=42)
        clf.fit(X_train, y_train)

        # Evaluate on Val
        if val_mask.sum() > 0:
            X_val = scaler.transform(embeddings[val_mask])
            y_val = labels[val_mask]
            proba_val = clf.predict_proba(X_val)[:, 1]
            auc_val = roc_auc_score(y_val, proba_val)
            if auc_val > best_auc_val:
                best_auc_val = auc_val
                best_C = C_val

    out.write(f'    Best C (by val AUC): {best_C}')

    clf_final = LogisticRegression(C=best_C, max_iter=2000, solver='lbfgs',
                                   class_weight='balanced', random_state=42)
    clf_final.fit(X_train, y_train)

    for set_name, mask in [('Val', val_mask), ('Test', test_mask)]:
        if mask.sum() == 0:
            continue
        X_set = scaler.transform(embeddings[mask])
        y_set = labels[mask]
        proba = clf_final.predict_proba(X_set)[:, 1]
        pred = clf_final.predict(X_set)
        auc = roc_auc_score(y_set, proba)
        ba = balanced_accuracy_score(y_set, pred)
        cm = confusion_matrix(y_set, pred)
        out.write(f'\n    {set_name} set (n={mask.sum()}, pos={y_set.sum()}, neg={len(y_set)-y_set.sum()}):')
        out.write(f'      AUC:               {auc:.4f}')
        out.write(f'      Balanced Accuracy: {ba:.4f}')
        out.write(f'      Confusion Matrix:')
        out.write(f'        TN={cm[0,0]}, FP={cm[0,1]}')
        out.write(f'        FN={cm[1,0]}, TP={cm[1,1]}')

    # ---- Part 2: 5-fold stratified CV on ALL data ----
    out.write('\n  --- Part 2: 5-fold Stratified CV (all data) ---')
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    fold_aucs = []
    fold_bas = []

    for fold_idx, (train_idx, test_idx) in enumerate(skf.split(embeddings, labels)):
        X_tr = embeddings[train_idx]
        y_tr = labels[train_idx]
        X_te = embeddings[test_idx]
        y_te = labels[test_idx]

        sc = StandardScaler()
        X_tr = sc.fit_transform(X_tr)
        X_te = sc.transform(X_te)

        clf = LogisticRegression(C=best_C, max_iter=2000, solver='lbfgs',
                                 class_weight='balanced', random_state=42)
        clf.fit(X_tr, y_tr)

        proba = clf.predict_proba(X_te)[:, 1]
        pred = clf.predict(X_te)

        try:
            auc = roc_auc_score(y_te, proba)
        except ValueError:
            auc = float('nan')
        ba = balanced_accuracy_score(y_te, pred)
        cm = confusion_matrix(y_te, pred)

        fold_aucs.append(auc)
        fold_bas.append(ba)

        out.write(f'    Fold {fold_idx + 1}: n_test={len(y_te)}, pos={y_te.sum()}, '
                  f'AUC={auc:.4f}, BA={ba:.4f}, '
                  f'CM=[TN={cm[0,0]} FP={cm[0,1]} FN={cm[1,0]} TP={cm[1,1]}]')

    fold_aucs = np.array(fold_aucs)
    fold_bas = np.array(fold_bas)
    out.write(f'\n    5-fold CV Summary:')
    out.write(f'      AUC:  {fold_aucs.mean():.4f} +/- {fold_aucs.std():.4f}  '
              f'(range: [{fold_aucs.min():.4f}, {fold_aucs.max():.4f}])')
    out.write(f'      BA:   {fold_bas.mean():.4f} +/- {fold_bas.std():.4f}  '
              f'(range: [{fold_bas.min():.4f}, {fold_bas.max():.4f}])')

    # Interpretation
    mean_auc = fold_aucs.mean()
    if mean_auc < 0.55:
        verdict = 'NO LINEAR SIGNAL - embeddings are not linearly separable for this task'
    elif mean_auc < 0.60:
        verdict = 'VERY WEAK linear signal - barely above chance'
    elif mean_auc < 0.65:
        verdict = 'WEAK linear signal - some separability but poor'
    elif mean_auc < 0.70:
        verdict = 'MODERATE linear signal'
    else:
        verdict = 'STRONG linear signal'
    out.write(f'\n    VERDICT: {verdict}')


# ============================================================
# C. KNN probe
# ============================================================
def run_knn_probe(embeddings, labels, splits, out):
    out.write('')
    out.write('=' * 70)
    out.write('[C] KNN PROBE')
    out.write('=' * 70)

    from sklearn.neighbors import KNeighborsClassifier
    from sklearn.model_selection import StratifiedKFold
    from sklearn.metrics import roc_auc_score, balanced_accuracy_score
    from sklearn.preprocessing import StandardScaler

    scaler = StandardScaler()
    X_all = scaler.fit_transform(embeddings)

    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

    for k in [5, 10, 20]:
        out.write(f'\n  --- k={k} ---')
        fold_aucs = []
        fold_bas = []

        for fold_idx, (train_idx, test_idx) in enumerate(skf.split(X_all, labels)):
            X_tr, y_tr = X_all[train_idx], labels[train_idx]
            X_te, y_te = X_all[test_idx], labels[test_idx]

            knn = KNeighborsClassifier(n_neighbors=k, weights='distance', n_jobs=-1)
            knn.fit(X_tr, y_tr)

            proba = knn.predict_proba(X_te)[:, 1]
            pred = knn.predict(X_te)

            try:
                auc = roc_auc_score(y_te, proba)
            except ValueError:
                auc = float('nan')
            ba = balanced_accuracy_score(y_te, pred)

            fold_aucs.append(auc)
            fold_bas.append(ba)

        fold_aucs = np.array(fold_aucs)
        fold_bas = np.array(fold_bas)
        out.write(f'    AUC: {fold_aucs.mean():.4f} +/- {fold_aucs.std():.4f}')
        out.write(f'    BA:  {fold_bas.mean():.4f} +/- {fold_bas.std():.4f}')

    out.write(f'\n    INTERPRETATION:')
    out.write(f'    If KNN AUC ~ 0.5, local neighborhoods are class-mixed.')
    out.write(f'    If KNN AUC >> 0.5, similar patients tend to share recurrence status.')


# ============================================================
# D. Embedding statistics
# ============================================================
def run_embedding_stats(embeddings, labels, out):
    out.write('')
    out.write('=' * 70)
    out.write('[D] EMBEDDING STATISTICS')
    out.write('=' * 70)

    # Compute L2 norms of mean-pooled embeddings
    norms = np.linalg.norm(embeddings, axis=1)
    mask_pos = labels == 1
    mask_neg = labels == 0

    out.write(f'\n  --- L2 Norms of mean-pooled embeddings ---')
    out.write(f'    All patients:  mean={norms.mean():.4f}, std={norms.std():.4f}, '
              f'min={norms.min():.4f}, max={norms.max():.4f}')
    out.write(f'    No Recurrence: mean={norms[mask_neg].mean():.4f}, std={norms[mask_neg].std():.4f}')
    out.write(f'    Recurrence:    mean={norms[mask_pos].mean():.4f}, std={norms[mask_pos].std():.4f}')

    # Cosine similarity analysis
    out.write(f'\n  --- Cosine Similarity Analysis ---')

    # Normalize for cosine
    norms_clipped = np.maximum(norms, 1e-8)
    emb_norm = embeddings / norms_clipped[:, np.newaxis]

    # Compute full cosine similarity matrix
    cos_sim = emb_norm @ emb_norm.T

    # Extract within-class and between-class similarities
    pos_indices = np.where(mask_pos)[0]
    neg_indices = np.where(mask_neg)[0]

    # Within-class similarities (exclude self-similarity on diagonal)
    within_pos = cos_sim[np.ix_(pos_indices, pos_indices)]
    within_neg = cos_sim[np.ix_(neg_indices, neg_indices)]

    # Remove diagonal (self-similarity = 1.0)
    n_pos = len(pos_indices)
    n_neg = len(neg_indices)
    within_pos_vals = within_pos[~np.eye(n_pos, dtype=bool)]
    within_neg_vals = within_neg[~np.eye(n_neg, dtype=bool)]

    # Between-class similarities
    between_vals = cos_sim[np.ix_(pos_indices, neg_indices)].flatten()

    out.write(f'    Within-class (No Recurrence):  mean={within_neg_vals.mean():.4f}, '
              f'std={within_neg_vals.std():.4f}')
    out.write(f'    Within-class (Recurrence):     mean={within_pos_vals.mean():.4f}, '
              f'std={within_pos_vals.std():.4f}')
    out.write(f'    Between-class:                 mean={between_vals.mean():.4f}, '
              f'std={between_vals.std():.4f}')

    within_all = np.concatenate([within_pos_vals, within_neg_vals])
    out.write(f'\n    All within-class:  mean={within_all.mean():.4f}')
    out.write(f'    All between-class: mean={between_vals.mean():.4f}')
    diff = within_all.mean() - between_vals.mean()
    out.write(f'    Difference (within - between): {diff:.6f}')

    if abs(diff) < 0.001:
        out.write(f'    INTERPRETATION: Cosine similarities are nearly identical within vs between classes.')
        out.write(f'    The embedding space does NOT cluster by recurrence status.')
    elif diff > 0.01:
        out.write(f'    INTERPRETATION: Patients with the same recurrence status are slightly more similar.')
    else:
        out.write(f'    INTERPRETATION: Minimal difference in within vs between class similarity.')

    # Inter-class vs intra-class Euclidean distance
    out.write(f'\n  --- Euclidean Distance Analysis ---')
    centroid_neg = embeddings[mask_neg].mean(axis=0)
    centroid_pos = embeddings[mask_pos].mean(axis=0)
    inter_dist = np.linalg.norm(centroid_pos - centroid_neg)
    out.write(f'    Distance between class centroids: {inter_dist:.4f}')

    # Average distance from each sample to its own class centroid
    intra_neg = np.mean(np.linalg.norm(embeddings[mask_neg] - centroid_neg, axis=1))
    intra_pos = np.mean(np.linalg.norm(embeddings[mask_pos] - centroid_pos, axis=1))
    out.write(f'    Avg distance to own centroid (No Recurrence): {intra_neg:.4f}')
    out.write(f'    Avg distance to own centroid (Recurrence):    {intra_pos:.4f}')
    avg_intra = (intra_neg * mask_neg.sum() + intra_pos * mask_pos.sum()) / len(labels)
    out.write(f'    Weighted avg intra-class distance: {avg_intra:.4f}')
    ratio = inter_dist / avg_intra if avg_intra > 0 else 0
    out.write(f'    Inter/Intra ratio: {ratio:.4f}')
    if ratio < 0.5:
        out.write(f'    INTERPRETATION: Class centroids are CLOSER than within-class spread.')
        out.write(f'    Classes heavily overlap in embedding space.')
    elif ratio < 1.0:
        out.write(f'    INTERPRETATION: Class separation is smaller than within-class variance.')
    else:
        out.write(f'    INTERPRETATION: Some class separation exists.')

    # Per-dimension analysis
    out.write(f'\n  --- Per-Dimension Statistics ---')
    dim_means = embeddings.mean(axis=0)
    dim_stds = embeddings.std(axis=0)
    out.write(f'    Dimension means: min={dim_means.min():.4f}, max={dim_means.max():.4f}, '
              f'mean_abs={np.abs(dim_means).mean():.4f}')
    out.write(f'    Dimension stds:  min={dim_stds.min():.4f}, max={dim_stds.max():.4f}, '
              f'mean={dim_stds.mean():.4f}')

    # Class-specific per-dim means
    dim_mean_neg = embeddings[mask_neg].mean(axis=0)
    dim_mean_pos = embeddings[mask_pos].mean(axis=0)
    dim_diff = dim_mean_pos - dim_mean_neg
    out.write(f'    Per-dim class difference (Recurrence - No): '
              f'mean_abs={np.abs(dim_diff).mean():.6f}, '
              f'max_abs={np.abs(dim_diff).max():.6f}')


# ============================================================
# E. Signal strength test
# ============================================================
def run_signal_test(embeddings, labels, out):
    out.write('')
    out.write('=' * 70)
    out.write('[E] SIGNAL STRENGTH TEST (per-dimension correlation)')
    out.write('=' * 70)

    from scipy import stats

    n_dims = embeddings.shape[1]
    correlations = np.zeros(n_dims)
    p_values = np.zeros(n_dims)

    for d in range(n_dims):
        r, p = stats.pointbiserialr(labels, embeddings[:, d])
        correlations[d] = r
        p_values[d] = p

    abs_r = np.abs(correlations)

    n_above_010 = (abs_r > 0.10).sum()
    n_above_005 = (abs_r > 0.05).sum()
    n_above_003 = (abs_r > 0.03).sum()
    n_above_002 = (abs_r > 0.02).sum()
    n_sig_005 = (p_values < 0.05).sum()
    n_sig_001 = (p_values < 0.01).sum()
    n_sig_bonf = (p_values < 0.05 / n_dims).sum()  # Bonferroni corrected

    out.write(f'\n    Total dimensions: {n_dims}')
    out.write(f'\n    Correlation |r| thresholds:')
    out.write(f'      |r| > 0.10: {n_above_010} dims ({100*n_above_010/n_dims:.1f}%)')
    out.write(f'      |r| > 0.05: {n_above_005} dims ({100*n_above_005/n_dims:.1f}%)')
    out.write(f'      |r| > 0.03: {n_above_003} dims ({100*n_above_003/n_dims:.1f}%)')
    out.write(f'      |r| > 0.02: {n_above_002} dims ({100*n_above_002/n_dims:.1f}%)')

    out.write(f'\n    Statistical significance:')
    out.write(f'      p < 0.05:                {n_sig_005} dims ({100*n_sig_005/n_dims:.1f}%)')
    out.write(f'      p < 0.01:                {n_sig_001} dims ({100*n_sig_001/n_dims:.1f}%)')
    out.write(f'      p < 0.05/{n_dims} (Bonferroni): {n_sig_bonf} dims')

    out.write(f'\n    Correlation distribution:')
    out.write(f'      Mean |r|: {abs_r.mean():.6f}')
    out.write(f'      Max |r|:  {abs_r.max():.6f}')
    out.write(f'      Median |r|: {np.median(abs_r):.6f}')

    # Show top 20 most correlated dimensions
    top_indices = np.argsort(abs_r)[::-1][:20]
    out.write(f'\n    Top 20 most correlated dimensions:')
    out.write(f'    {"Dim":>6}  {"r":>8}  {"p":>12}  {"|r|":>8}')
    out.write(f'    {"---":>6}  {"---":>8}  {"---":>12}  {"---":>8}')
    for idx in top_indices:
        out.write(f'    {idx:6d}  {correlations[idx]:8.5f}  {p_values[idx]:12.4e}  {abs_r[idx]:8.5f}')

    # Expected |r| under null hypothesis (random label assignment)
    # For n samples, expected max |r| under null ~ sqrt(2 * ln(n_dims) / n)
    n = len(labels)
    expected_max_r_null = np.sqrt(2 * np.log(n_dims) / n)
    out.write(f'\n    Null hypothesis reference:')
    out.write(f'      Expected max |r| under random labels: ~{expected_max_r_null:.4f}')
    out.write(f'      Observed max |r|: {abs_r.max():.4f}')
    if abs_r.max() < expected_max_r_null * 1.5:
        out.write(f'      VERDICT: Observed max correlation is within expected range of RANDOM NOISE.')
        out.write(f'      No individual embedding dimension carries meaningful predictive signal.')
    elif abs_r.max() < expected_max_r_null * 3:
        out.write(f'      VERDICT: Some dimensions show modest signal above noise level.')
    else:
        out.write(f'      VERDICT: Strong individual dimension signal detected.')

    return correlations, p_values


# ============================================================
# Main
# ============================================================
def main():
    args = parse_args()
    out = TeeWriter()

    out.write('=' * 70)
    out.write('EMBEDDING DIAGNOSTIC: Mean-Pooled Phikon-v2 for TCGA-BRCA Recurrence')
    out.write('=' * 70)
    out.write(f'Embedding dir: {args.embed_dir}')
    out.write(f'Clinical data: {args.clinical_data}')
    out.write(f'Patient split: {args.patient_split}')
    out.write(f'Output dir:    {args.output_dir}')
    out.write(f'L2 normalize:  {args.l2_normalize}')
    out.write(f'Time:          {time.strftime("%Y-%m-%d %H:%M:%S")}')
    out.write('')

    # Create output directory
    os.makedirs(args.output_dir, exist_ok=True)

    # Load data
    embeddings, labels, splits, sids, n_tiles = load_data(args, out)

    # A. Visualization
    try:
        run_visualization(embeddings, labels, args.output_dir, out)
    except Exception as e:
        out.write(f'\n[WARNING] Visualization failed: {e}')
        import traceback
        out.write(traceback.format_exc())

    # B. Linear probe
    try:
        run_linear_probe(embeddings, labels, splits, out)
    except Exception as e:
        out.write(f'\n[WARNING] Linear probe failed: {e}')
        import traceback
        out.write(traceback.format_exc())

    # C. KNN probe
    try:
        run_knn_probe(embeddings, labels, splits, out)
    except Exception as e:
        out.write(f'\n[WARNING] KNN probe failed: {e}')
        import traceback
        out.write(traceback.format_exc())

    # D. Embedding statistics
    try:
        run_embedding_stats(embeddings, labels, out)
    except Exception as e:
        out.write(f'\n[WARNING] Embedding statistics failed: {e}')
        import traceback
        out.write(traceback.format_exc())

    # E. Signal strength test
    try:
        run_signal_test(embeddings, labels, out)
    except Exception as e:
        out.write(f'\n[WARNING] Signal strength test failed: {e}')
        import traceback
        out.write(traceback.format_exc())

    # Save summary
    out.write('')
    out.write('=' * 70)
    out.write('[DONE]')
    out.write('=' * 70)

    summary_path = os.path.join(args.output_dir, 'embedding_diagnostic_summary.txt')
    with open(summary_path, 'w') as f:
        f.write(out.get_text())
    print(f'\nSummary saved to: {summary_path}')


if __name__ == '__main__':
    main()
