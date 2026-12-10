"""Rerun a single 800-patient experiment by name, reusing the exact config from
run_800patient_experiments.py (same BASE_ARGS + per-experiment extra_args).

Usage:
    python _rerun_exp.py exp800_baseline
    python _rerun_exp.py exp800_ba_crit

Writes per-fold results and experiment_log.txt into
K:\\TCGA-BRCA\\mil\\results_800\\<experiment_name>\\ (via run_experiment()).
"""
import sys

sys.path.insert(0, r'K:\TCGA-BRCA\mil')
import run_800patient_experiments as R  # noqa: E402


def main():
    if len(sys.argv) < 2:
        print('[RERUN] Missing experiment name argument', flush=True)
        sys.exit(2)
    name = sys.argv[1]
    exp = next((e for e in R.EXPERIMENTS if e['name'] == name), None)
    if exp is None:
        print(f'[RERUN] Unknown experiment: {name}', flush=True)
        sys.exit(2)
    print(f"[RERUN] Launching {name}: {exp['desc']}", flush=True)
    ok = R.run_experiment(exp)
    print(f"[RERUN] Finished {name}, success={ok}", flush=True)


if __name__ == '__main__':
    main()
