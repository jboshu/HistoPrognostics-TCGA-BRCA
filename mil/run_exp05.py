"""Re-run just exp05 with error catching"""
import subprocess, sys, os, traceback

PYTHON = r"E:\work\HistoPrognostics-main\.venv_rocm\Scripts\python.exe"
MIL_DIR = r"E:\work\HistoPrognostics-main\mil"
MAIN = os.path.join(MIL_DIR, "main_nmil.py")

EMB_UNSUP = r"..\contrastive\data\embeddings_front_20x_unsupervised"

cmd = [
    PYTHON, MAIN,
    "--dir_images", r"..\data\extracted_tiles_front_20x",
    "--dir_embeddings", EMB_UNSUP,
    "--patient_set_split", "patient_set_split.xlsx",
    "--clinical_dataframe", "clinical_data.xlsx",
    "--dir_results", "results/",
    "--experiment_name", "exp05_multimodal",
    "--classes", "No_Recurrence", "Recurrence",
    "--clinical_data", "Age", "Gender", "ER_status",
    "--only_images", "False",
    "--only_clinical", "False",
    "--aggregation", "attentionMIL",
    "--iterations", "3",
    "--epochs", "200",
    "--max_instances", "64",
    "--neurons_1", "1024",
    "--neurons_att_1", "1024",
]

print(f"Running: {' '.join(cmd)}")
print(f"CWD: {MIL_DIR}")
print("=" * 80)

try:
    result = subprocess.run(cmd, cwd=MIL_DIR, text=True, timeout=3600)
    print(f"\nReturn code: {result.returncode}")
except subprocess.TimeoutExpired:
    print("\nTIMEOUT after 1 hour")
except Exception as e:
    print(f"\nException: {e}")
    traceback.print_exc()
