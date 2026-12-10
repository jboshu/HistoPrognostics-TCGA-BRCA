"""
TCGA-BRCA NMIL Classification -- 200-patient experiments
Runs all 7 NMIL experiments with full 200-patient cohort.

Space strategy:
  - Code (E:): E:\work\HistoPrognostics-main\mil\main_nmil.py (with bug fixes)
  - Tiles (G:): G:\TCGA-BRCA\data\extracted_tiles_front_20x
  - Regions (G:): G:\TCGA-BRCA\data\extracted_tiles_front_20x_regions
  - Embeddings (E:): E:\work\HistoPrognostics-main\contrastive\data\embeddings_front_20x_*
  - Results (G:): G:\TCGA-BRCA\mil\results\
"""

import subprocess
import sys
import time
import os

PYTHON = r'E:\work\HistoPrognostics-main\.venv_rocm\Scripts\python.exe'
MAIN_NMIL = r'E:\work\HistoPrognostics-main\mil\main_nmil.py'

# Data paths
DIR_IMAGES = r'G:\TCGA-BRCA\data\extracted_tiles_front_20x'
DIR_EMBED_IMAGENET = r'E:\work\HistoPrognostics-main\contrastive\data\embeddings_front_20x_imagenet'
DIR_EMBED_UNSUP   = r'E:\work\HistoPrognostics-main\contrastive\data\embeddings_front_20x_unsupervised'
DIR_EMBED_WEAK    = r'E:\work\HistoPrognostics-main\contrastive\data\embeddings_front_20x_bcgweak'
PATIENT_SPLIT     = r'G:\TCGA-BRCA\patient_set_split.xlsx'
CLINICAL_DATA     = r'G:\TCGA-BRCA\clinical_data.xlsx'
DIR_RESULTS       = os.path.join(r'G:\TCGA-BRCA\mil\results', '')  # adds single trailing os.sep

# Common args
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
        'name': 'exp01_imagenet_imgonly',
        'extra': [
            '--dir_embeddings', DIR_EMBED_IMAGENET,
            '--experiment_name', 'exp01_imagenet_imgonly',
            '--only_images', 'True',
            '--only_clinical', 'False',
            '--aggregation', 'attentionMIL',
        ]
    },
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
        'name': 'exp03_weak_imgonly',
        'extra': [
            '--dir_embeddings', DIR_EMBED_WEAK,
            '--experiment_name', 'exp03_weak_imgonly',
            '--only_images', 'True',
            '--only_clinical', 'False',
            '--aggregation', 'attentionMIL',
        ]
    },
    {
        'name': 'exp04_clinical_only',
        'extra': [
            '--dir_embeddings', DIR_EMBED_UNSUP,  # not used but required by argparse
            '--experiment_name', 'exp04_clinical_only',
            '--only_images', 'False',
            '--only_clinical', 'True',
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

    # Ensure result directory exists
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
    # Ensure results directory exists
    os.makedirs(DIR_RESULTS, exist_ok=True)

    print(f'TCGA-BRCA NMIL 200-patient experiments')
    print(f'Train=140, Val=20, Test=40')
    print(f'Total experiments: {len(EXPERIMENTS)}')
    print(f'Iterations per experiment: 5')
    print(f'Epochs: 200 (with early stopping)')
    print(f'Max instances per bag: 64')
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
    print(f'ALL EXPERIMENTS COMPLETE ({total_mins:.1f} minutes total)')
    print(f'{"="*70}')

    for name, ok in results:
        status = 'OK' if ok else 'FAILED'
        print(f'  [{status}] {name}')

    print(f'\nResults saved to: {DIR_RESULTS}')
