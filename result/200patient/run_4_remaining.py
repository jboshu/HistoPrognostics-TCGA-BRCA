"""
TCGA-BRCA NMIL -- Re-run 4 failed experiments after embedding validation fix.
Failed experiments: exp02, exp05, exp06, exp07 (all use unsupervised embeddings)
Root cause was TCGA-A2-A0SV.npy corrupted shape (1,1) -- now skipped by validation.
"""

import subprocess
import sys
import time
import os

PYTHON = r'E:\work\HistoPrognostics-main\.venv_rocm\Scripts\python.exe'
MAIN_NMIL = r'E:\work\HistoPrognostics-main\mil\main_nmil.py'

# Data paths
DIR_IMAGES = r'G:\TCGA-BRCA\data\extracted_tiles_front_20x'
DIR_EMBED_UNSUP = r'E:\work\HistoPrognostics-main\contrastive\data\embeddings_front_20x_unsupervised'
PATIENT_SPLIT = r'G:\TCGA-BRCA\patient_set_split.xlsx'
CLINICAL_DATA = r'G:\TCGA-BRCA\clinical_data.xlsx'
DIR_RESULTS = os.path.join(r'G:\TCGA-BRCA\mil\results', '')

COMMON = [
    '--dir_images', DIR_IMAGES,
    '--patient_set_split', PATIENT_SPLIT,
    '--clinical_dataframe', CLINICAL_DATA,
    '--dir_results', DIR_RESULTS,
    '--iterations', '5',
    '--epochs', '200',
    '--max_instances', '64',
    '--early_stopping', 'True',
    '--scheduler', 'True',
    '--class_weights_enable', 'True',
    '--loss_function', 'tversky',
]

EXPERIMENTS = [
    {
        'name': 'exp02_unsupervised_imgonly',
        'extra': [
            '--dir_embeddings', DIR_EMBED_UNSUP,
            '--experiment_name', 'exp02_unsupervised_imgonly',
            '--only_images', 'True',
            '--only_clinical', 'False',
            '--aggregation', 'attentionMIL',
        ]
    },
    {
        'name': 'exp05_multimodal',
        'extra': [
            '--dir_embeddings', DIR_EMBED_UNSUP,
            '--experiment_name', 'exp05_multimodal',
            '--only_images', 'False',
            '--only_clinical', 'False',
            '--aggregation', 'attentionMIL',
        ]
    },
    {
        'name': 'exp06_mean_pool',
        'extra': [
            '--dir_embeddings', DIR_EMBED_UNSUP,
            '--experiment_name', 'exp06_mean_pool',
            '--only_images', 'True',
            '--only_clinical', 'False',
            '--aggregation', 'mean',
        ]
    },
    {
        'name': 'exp07_max_pool',
        'extra': [
            '--dir_embeddings', DIR_EMBED_UNSUP,
            '--experiment_name', 'exp07_max_pool',
            '--only_images', 'True',
            '--only_clinical', 'False',
            '--aggregation', 'max',
        ]
    },
]


def run_experiment(exp, idx, total):
    name = exp['name']
    print(f'\n{"="*70}')
    print(f'[{idx}/{total}] Starting: {name}')
    print(f'{"="*70}')

    cmd = [PYTHON, MAIN_NMIL] + COMMON + exp['extra']
    os.makedirs(os.path.join(DIR_RESULTS, name), exist_ok=True)

    t0 = time.time()
    result = subprocess.run(cmd, capture_output=False, text=True)
    elapsed = time.time() - t0

    if result.returncode != 0:
        print(f'[ERROR] {name} failed with exit code {result.returncode}')
        return False
    else:
        mins = elapsed / 60
        print(f'[OK] {name} completed in {mins:.1f} minutes')
        return True


if __name__ == '__main__':
    os.makedirs(DIR_RESULTS, exist_ok=True)

    print(f'TCGA-BRCA NMIL -- Re-running 4 failed experiments')
    print(f'Fix: embedding shape validation skips corrupted TCGA-A2-A0SV.npy')
    print(f'Total experiments: {len(EXPERIMENTS)}')
    print(f'Iterations per experiment: 5, Epochs: 200 (early stopping)')
    print(f'Results: {DIR_RESULTS}')
    print()

    results = []
    total_start = time.time()

    for i, exp in enumerate(EXPERIMENTS, 1):
        ok = run_experiment(exp, i, len(EXPERIMENTS))
        results.append((exp['name'], ok))

    total_elapsed = time.time() - total_start
    total_mins = total_elapsed / 60

    print(f'\n{"="*70}')
    print(f'ALL 4 EXPERIMENTS COMPLETE ({total_mins:.1f} minutes total)')
    print(f'{"="*70}')

    for name, ok in results:
        status = 'OK' if ok else 'FAILED'
        print(f'  [{status}] {name}')

    print(f'\nResults saved to: {DIR_RESULTS}')
