"""Diagnostic: verify data label integrity for 800-patient cohort.
Checks: SID matching, recurrence label distribution, embedding existence.
Run with: C:\Python313\python.exe diag_labels.py (no GPU needed)
"""
import os
import pandas as pd
import numpy as np

PATIENT_SPLIT = r'K:\TCGA-BRCA\patient_set_split_800.xlsx'
CLINICAL_DATA = r'K:\TCGA-BRCA\clinical_data_800.xlsx'
EMBED_DIR = r'E:\work\HistoPrognostics-main\contrastive\data\embeddings_front_20x_phikon-v2'
TILES_DIR = r'K:\data\extracted_tiles_front_20x'

# ============================================================
# Load data
# ============================================================
print('[1] Loading data files...')
split_df = pd.read_excel(PATIENT_SPLIT)
clinical_df = pd.read_excel(CLINICAL_DATA)

print(f'    Split: {len(split_df)} rows, columns: {list(split_df.columns)}')
print(f'    Clinical: {len(clinical_df)} rows, columns: {list(clinical_df.columns)}')

# ============================================================
# Check split file
# ============================================================
print('\n[2] Patient split distribution:')
print(split_df['Set'].value_counts().to_string())

# ============================================================
# Check clinical data
# ============================================================
print('\n[3] Clinical data - recurrence distribution:')
print(clinical_df['recurrence'].value_counts().to_string())
print(f'    Total with recurrence info: {clinical_df["recurrence"].notna().sum()}')
print(f'    Missing recurrence: {clinical_df["recurrence"].isna().sum()}')

# ============================================================
# Check SID matching between split and clinical
# ============================================================
print('\n[4] SID matching check:')
split_sids = set(split_df['WSI_OLD'].astype(str).tolist())
# Try both patient_id and SID columns
if 'patient_id' in clinical_df.columns:
    clin_sids_pid = set(clinical_df['patient_id'].astype(str).tolist())
    match_pid = split_sids & clin_sids_pid
    print(f'    Split SIDs: {len(split_sids)}')
    print(f'    Clinical patient_id: {len(clin_sids_pid)}')
    print(f'    Matched via patient_id: {len(match_pid)}')
    unmatched_split = split_sids - clin_sids_pid
    if unmatched_split:
        print(f'    Split SIDs NOT in clinical patient_id: {len(unmatched_split)}')
        print(f'    Examples: {list(unmatched_split)[:10]}')

if 'SID' in clinical_df.columns:
    clin_sids_sid = set(clinical_df['SID'].astype(str).tolist())
    match_sid = split_sids & clin_sids_sid
    print(f'    Clinical SID column: {len(clin_sids_sid)}')
    print(f'    Matched via SID: {len(match_sid)}')

# ============================================================
# Check how main_nmil.py looks up labels (the actual code path)
# ============================================================
print('\n[5] Simulating label lookup (as main_nmil.py does):')
# The code does: clinical_dataframe.loc[clinical_dataframe['patient_id'] == SID]
# If that fails: clinical_dataframe.loc[clinical_dataframe['SID'] == int(SID)]
found_count = 0
not_found = []
label_counts = {'Yes': 0, 'No': 0, 'other': 0, 'not_found': 0}

for SID in split_df['WSI_OLD'].tolist():
    SID_str = str(SID)
    # Try patient_id first
    row = clinical_df.loc[clinical_df['patient_id'] == SID_str]
    if len(row) == 0:
        # Try SID as int
        try:
            row = clinical_df.loc[clinical_df['SID'] == int(SID)]
        except:
            pass
    if len(row) == 0:
        label_counts['not_found'] += 1
        not_found.append(SID_str)
    else:
        rec = str(row['recurrence'].item())
        if rec == 'Yes':
            label_counts['Yes'] += 1
        elif rec == 'No':
            label_counts['No'] += 1
        else:
            label_counts['other'] += 1

print(f'    Label lookup results: {label_counts}')
if not_found:
    print(f'    NOT FOUND examples (first 10): {not_found[:10]}')

# ============================================================
# Per-set label distribution
# ============================================================
print('\n[6] Per-set recurrence distribution:')
for set_name in ['Train', 'Val', 'Test']:
    set_sids = split_df.loc[split_df['Set'] == set_name, 'WSI_OLD'].tolist()
    yes_count = 0
    no_count = 0
    missing = 0
    for SID in set_sids:
        SID_str = str(SID)
        row = clinical_df.loc[clinical_df['patient_id'] == SID_str]
        if len(row) == 0:
            try:
                row = clinical_df.loc[clinical_df['SID'] == int(SID)]
            except:
                pass
        if len(row) == 0:
            missing += 1
        else:
            rec = str(row['recurrence'].item())
            if rec == 'Yes':
                yes_count += 1
            elif rec == 'No':
                no_count += 1
            else:
                missing += 1
    total = yes_count + no_count + missing
    print(f'    {set_name}: {total} patients, Yes={yes_count}, No={no_count}, missing={missing}, '
          f'ratio={yes_count/(yes_count+no_count) if (yes_count+no_count)>0 else 0:.3f}')

# ============================================================
# Check embedding files exist for all split patients
# ============================================================
print('\n[7] Embedding file check:')
emb_files = set(f.replace('.npy', '') for f in os.listdir(EMBED_DIR) if f.endswith('.npy'))
split_sids_list = split_df['WSI_OLD'].astype(str).tolist()
missing_emb = [s for s in split_sids_list if s not in emb_files]
print(f'    Embedding files: {len(emb_files)}')
print(f'    Split patients: {len(split_sids_list)}')
print(f'    Missing embeddings: {len(missing_emb)}')
if missing_emb:
    print(f'    Examples: {missing_emb[:10]}')

# ============================================================
# Check tile directories exist
# ============================================================
print('\n[8] Tile directory check:')
tile_dirs = set(os.listdir(TILES_DIR))
missing_tiles = [s for s in split_sids_list if s not in tile_dirs]
print(f'    Tile directories: {len(tile_dirs)}')
print(f'    Missing tile dirs: {len(missing_tiles)}')
if missing_tiles:
    print(f'    Examples: {missing_tiles[:10]}')

# ============================================================
# Cross-check: do SIDs in split match embedding file names exactly?
# ============================================================
print('\n[9] SID format check:')
print(f'    Split SID examples: {split_sids_list[:5]}')
print(f'    Embed file examples: {list(emb_files)[:5]}')
print(f'    Split SID dtype: {split_df["WSI_OLD"].dtype}')
# Check if there's a type mismatch (int vs str)
if split_df['WSI_OLD'].dtype in [np.int64, np.float64]:
    print('    WARNING: WSI_OLD is numeric! Embedding files are named as strings.')
    print('    This could cause matching issues if not converted properly.')

print('\n[DONE]')
