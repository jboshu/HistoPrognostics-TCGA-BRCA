"""Run all 7 NMIL experiments sequentially"""
import subprocess
import sys
import os
import time
from datetime import datetime

PYTHON = r"E:\work\HistoPrognostics-main\.venv_rocm\Scripts\python.exe"
MIL_DIR = r"E:\work\HistoPrognostics-main\mil"
MAIN = os.path.join(MIL_DIR, "main_nmil.py")

# Common arguments
common = {
    "--dir_images": r"..\data\extracted_tiles_front_20x",
    "--patient_set_split": "patient_set_split.xlsx",
    "--clinical_dataframe": "clinical_data.xlsx",
    "--dir_results": "results/",
    "--classes": "No_Recurrence Recurrence",
    "--clinical_data": "Age Gender ER_status",
    "--aggregation": "attentionMIL",
    "--iterations": "3",
    "--epochs": "200",
    "--max_instances": "64",
    "--neurons_1": "1024",
    "--neurons_att_1": "1024",
}

# Embedding directories
EMB_IMAGENET = r"..\contrastive\data\embeddings_front_20x_imagenet"
EMB_UNSUP = r"..\contrastive\data\embeddings_front_20x_unsupervised"
EMB_WEAK = r"..\contrastive\data\embeddings_front_20x_bcgweak"

experiments = [
    {
        "name": "exp01_imagenet_imgonly",
        "desc": "Exp 1: ImageNet embeddings + attentionMIL (img only)",
        "overrides": {
            "--dir_embeddings": EMB_IMAGENET,
            "--only_images": "True",
            "--only_clinical": "False",
        }
    },
    {
        "name": "exp02_unsupervised_imgonly",
        "desc": "Exp 2: Unsupervised contrastive embeddings + attentionMIL (img only)",
        "overrides": {
            "--dir_embeddings": EMB_UNSUP,
            "--only_images": "True",
            "--only_clinical": "False",
        }
    },
    {
        "name": "exp03_weak_imgonly",
        "desc": "Exp 3: Weakly supervised contrastive embeddings + attentionMIL (img only)",
        "overrides": {
            "--dir_embeddings": EMB_WEAK,
            "--only_images": "True",
            "--only_clinical": "False",
        }
    },
    {
        "name": "exp04_clinical_only",
        "desc": "Exp 4: Clinical data only (no images)",
        "overrides": {
            "--dir_embeddings": EMB_IMAGENET,  # needed for dataset init, not used
            "--only_images": "False",
            "--only_clinical": "True",
        }
    },
    {
        "name": "exp05_multimodal",
        "desc": "Exp 5: Multimodal fusion (unsupervised + clinical, attentionMIL)",
        "overrides": {
            "--dir_embeddings": EMB_UNSUP,
            "--only_images": "False",
            "--only_clinical": "False",
        }
    },
    {
        "name": "exp06_mean_pool",
        "desc": "Exp 6: Mean pooling ablation (unsupervised, img only)",
        "overrides": {
            "--dir_embeddings": EMB_UNSUP,
            "--only_images": "True",
            "--only_clinical": "False",
            "--aggregation": "mean",
        }
    },
    {
        "name": "exp07_max_pool",
        "desc": "Exp 7: Max pooling ablation (unsupervised, img only)",
        "overrides": {
            "--dir_embeddings": EMB_UNSUP,
            "--only_images": "True",
            "--only_clinical": "False",
            "--aggregation": "max",
        }
    },
]

def build_cmd(exp):
    args = [PYTHON, MAIN]
    # Common args
    merged = dict(common)
    merged.update(exp["overrides"])
    merged["--experiment_name"] = exp["name"]
    for key, val in merged.items():
        args.append(key)
        if key in ("--classes", "--clinical_data"):
            args.extend(val.split())
        else:
            args.append(val)
    return args

# Run experiments
total = len(experiments)
start_time = time.time()
results_summary = []

for idx, exp in enumerate(experiments):
    exp_start = time.time()
    print(f"\n{'='*80}")
    print(f"[{idx+1}/{total}] {exp['desc']}")
    print(f"[{idx+1}/{total}] Started at: {datetime.now().strftime('%H:%M:%S')}")
    print(f"{'='*80}")

    cmd = build_cmd(exp)
    # Fix: classes and clinical_data need to be passed as separate args
    # Rebuild properly
    args = [PYTHON, MAIN]
    merged = dict(common)
    merged.update(exp["overrides"])
    merged["--experiment_name"] = exp["name"]

    for key, val in merged.items():
        args.append(key)
        if key in ("--classes", "--clinical_data"):
            for v in val.split():
                args.append(v)
        else:
            args.append(val)

    try:
        result = subprocess.run(
            args,
            cwd=MIL_DIR,
            capture_output=False,
            text=True,
            timeout=3600  # 1 hour max per experiment
        )
        elapsed = time.time() - exp_start
        if result.returncode == 0:
            print(f"\n[{idx+1}/{total}] COMPLETED in {elapsed/60:.1f} min")
            results_summary.append((exp["name"], "OK", f"{elapsed/60:.1f}min"))
        else:
            print(f"\n[{idx+1}/{total}] FAILED (returncode={result.returncode}) in {elapsed/60:.1f} min")
            results_summary.append((exp["name"], f"FAIL(rc={result.returncode})", f"{elapsed/60:.1f}min"))
    except subprocess.TimeoutExpired:
        elapsed = time.time() - exp_start
        print(f"\n[{idx+1}/{total}] TIMEOUT after {elapsed/60:.1f} min")
        results_summary.append((exp["name"], "TIMEOUT", f"{elapsed/60:.1f}min"))
    except Exception as e:
        elapsed = time.time() - exp_start
        print(f"\n[{idx+1}/{total}] ERROR: {e}")
        results_summary.append((exp["name"], f"ERROR: {e}", f"{elapsed/60:.1f}min"))

total_elapsed = time.time() - start_time
print(f"\n{'='*80}")
print(f"ALL EXPERIMENTS COMPLETED in {total_elapsed/60:.1f} min")
print(f"{'='*80}")
print(f"\nSummary:")
for name, status, dur in results_summary:
    print(f"  {name:<35} {status:<15} {dur}")
